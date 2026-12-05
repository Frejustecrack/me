#!/usr/bin/env python3
"""Solver for bi0sCTF 'frostyy'  --  FROST2 TS-UF-3 forgery.

Self-contained: no import of frost2.py, no third-party dependency.
Only the group constants and the two hash/verification rules are needed.

The bug is in challenge.py:

    if party not in issued or party in ppo_used:
        print("PPO unavailable for that party.")

`ppo_used` is a per-party set, so we can collect a preprocessing token from
EVERY honest party, although only one is supposed to be the budget.  Meanwhile
the "trivial" guard (S2 == S3) demands that the second honest party answered
too.  That is exactly the TS-UF-3 setting of Bellare--Crites--Komlo--Maller--
Tessaro--Zhu (CRYPTO'22, 5.4 / Fig. 12), where FROST2 is forgeable:

    let B = {h0,h1,c0}   be the requested signer set,
        A = {h0,c0,c1}   be the set we want to forge for,
        g = L_h0^A / L_h0^B

    pp_h0 = (R1,S1) <- PPO(h0)
    pp_h1 = (R2,S2) <- PPO(h1)
    pp_c0 = ( R1^(g-1)/R2 , S1^(g-1)/S2 )        <- glued token, ours to choose
    z1    <- PSignO(h0, {pp_h0,pp_h1,pp_c0})
    d     <- H1(vk, request) ;  R <- R1^g * S1^(g*d) ;  c <- H2(vk, M, R)
    z     <- g*z1 + c*( L_c0^A*sk_c0 + L_c1^A*sk_c1 )

    g^z = R * pk^c  in G, while nobody ever signed for A.

Usage:
    python3 solve.py                        # local: python3 -u challenge.py
    python3 solve.py --host H --port P      # remote instance
"""
import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time

MODULUS = int("FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3BE39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA051015728E5A8AAAC42DAD33170D04507A33A85521ABDF1CBA64ECFB850458DBEF0A8AEA71575D060C7DB3970F85A6E1E4C7ABF5AE8CDB0933D71E8C94E04A25619DCEE3D2261AD2EE6BF12FFA06D98A0864D87602733EC86A64521F2B18177B200CBBE117577A615D6C770988C0BAD946E208E24FA074E5AB3143DB5BFCE0FD108E4B82D120A93AD2CAFFFFFFFFFFFFFFFF", 16)
ORDER = (MODULUS - 1) // 2
GENERATOR = 2
ELEMENT_BYTES = (MODULUS.bit_length() + 7) // 8
SCALAR_BYTES = (ORDER.bit_length() + 7) // 8


# --------------------------------------------------------------------------- #
# frost2.py logic, copied verbatim where it matters
# --------------------------------------------------------------------------- #
def lagrange(party, signers):
    numerator = denominator = 1
    for j in signers:
        if j != party:
            numerator = numerator * j % ORDER
            denominator = denominator * (j - party) % ORDER
    return numerator * pow(denominator, -1, ORDER) % ORDER


def request_bytes(message, signers, tokens):
    out = len(message).to_bytes(8, "big") + message
    out += len(signers).to_bytes(8, "big")
    for i in signers:
        out += i.to_bytes(SCALAR_BYTES, "big")
        out += b"".join(x.to_bytes(ELEMENT_BYTES, "big") for x in tokens[i])
    return out


def hash_to_scalar(domain, *parts):
    data = domain + b"".join(len(x).to_bytes(8, "big") + x for x in parts)
    return int.from_bytes(hashlib.shake_256(data).digest(2 * SCALAR_BYTES), "big") % ORDER


def signing_parameters(pk, message, signers, tokens):
    vk = pk.to_bytes(ELEMENT_BYTES, "big")
    d = hash_to_scalar(b"FROST2-H1-v1", vk, request_bytes(message, signers, tokens))

    R = 1
    for i in signers:
        R_i, S_i = tokens[i]
        R = R * R_i * pow(S_i, d, MODULUS) % MODULUS

    c = hash_to_scalar(b"FROST2-H2-v1", vk, message, R.to_bytes(ELEMENT_BYTES, "big"))
    return d, R, c


def verify(pk, message, signature):
    R, z = signature
    c = hash_to_scalar(b"FROST2-H2-v1", pk.to_bytes(ELEMENT_BYTES, "big"), message,
                       R.to_bytes(ELEMENT_BYTES, "big"))
    return pow(GENERATOR, z, MODULUS) == R * pow(pk, c, MODULUS) % MODULUS


# --------------------------------------------------------------------------- #
# line IO over a subprocess pipe or a TCP socket
# --------------------------------------------------------------------------- #
class IO:
    def __init__(self, stall=15.0, probes=2):
        self.buf = b""
        self.at_prompt = False
        self.stall = stall          # seconds without data before we poke the service
        self.probes = probes        # how many newline probes we may send
        self.log = []

    def _read_some(self):
        raise NotImplementedError

    def _write(self, data):
        raise NotImplementedError

    def recv_until(self, marker):
        while marker not in self.buf:
            try:
                chunk = self._read_some()
            except socket.timeout:
                if self.probes > 0:
                    self.probes -= 1
                    self.log.append("stall -> sending probe newline")
                    self._write(b"\n")
                    continue
                raise TimeoutError(
                    "no data from the service (got so far: %r)" % self.buf[:400])
            if not chunk:
                raise EOFError(self.buf.decode(errors="replace"))
            self.buf += chunk
        idx = self.buf.index(marker) + len(marker)
        out, self.buf = self.buf[:idx], self.buf[idx:]
        return out.decode(errors="replace")

    def readline(self):
        return self.recv_until(b"\n")

    def sendline(self, s):
        if isinstance(s, str):
            s = s.encode()
        self._write(s + b"\n")
        self.at_prompt = False

    def drain(self):
        while True:
            try:
                chunk = self._read_some()
            except (OSError, socket.timeout):
                break
            if not chunk:
                break
            self.buf += chunk
        out, self.buf = self.buf, b""
        return out.decode(errors="replace")

    def menu(self):
        if self.at_prompt:
            self.at_prompt = False
            return ""
        self.at_prompt = True
        return self.recv_until(b"> ")


class ProcIO(IO):
    def __init__(self, argv, cwd):
        super().__init__()
        self.p = subprocess.Popen(argv, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, cwd=cwd)

    def _read_some(self):
        try:
            return os.read(self.p.stdout.fileno(), 65536)
        except OSError:
            return b""

    def _write(self, data):
        self.p.stdin.write(data)
        self.p.stdin.flush()


class SockIO(IO):
    def __init__(self, host, port, stall=15.0):
        super().__init__(stall=stall)
        self.s = socket.create_connection((host, port), timeout=15)
        self.s.settimeout(stall)

    def _read_some(self):
        return self.s.recv(4096)

    def _write(self, data):
        self.s.sendall(data)


def ints(s):
    return tuple(int(x) for x in re.findall(r"\d+", s))


def parse_banner(text):
    pk = int(re.search(r"Public key:\s*(0x[0-9a-fA-F]+)", text).group(1), 16)
    message = bytes.fromhex(re.search(r"Message:\s*([0-9a-fA-F]+)", text).group(1))
    honest = ints(re.search(r"Honest parties:[^\n]*", text).group(0))
    corrupt = ints(re.search(r"Compromised parties:[^\n]*", text).group(0))
    shares = {int(i): int(v, 16)
              for i, v in re.findall(r"x_(\d+) = (0x[0-9a-fA-F]+)", text)}
    return dict(pk=pk, message=message, honest=honest, corrupt=corrupt, shares=shares)


def get_token(io, party):
    io.menu()
    io.sendline("1")
    io.recv_until(b"Honest party ID: ")
    io.sendline(str(party))
    line = io.readline()
    nums = re.findall(r"0x[0-9a-fA-F]+", line)
    if len(nums) != 2:
        raise RuntimeError(f"no token for party {party}: {line!r}")
    return (int(nums[0], 16), int(nums[1], 16))


def solve(io):
    prm = parse_banner(io.menu())
    h0, h1 = prm["honest"]
    c0, c1 = prm["corrupt"]
    message, pk, shares = prm["message"], prm["pk"], prm["shares"]

    print(f"[*] honest=({h0},{h1}) corrupt=({c0},{c1})")

    # round 1: one token from EACH honest party (the harness bug)
    R1, S1 = get_token(io, h0)
    R2, S2 = get_token(io, h1)

    requested = tuple(sorted((h0, h1, c0)))    # what the service expects
    forged = tuple(sorted((h0, c0, c1)))       # what our signature will be for
    gamma = lagrange(h0, forged) * pow(lagrange(h0, requested), -1, ORDER) % ORDER

    glue = (pow(R1, gamma - 1, MODULUS) * pow(R2, -1, MODULUS) % MODULUS,
            pow(S1, gamma - 1, MODULUS) * pow(S2, -1, MODULUS) % MODULUS)

    tokens = {h0: (R1, S1), h1: (R2, S2), c0: glue}

    # round 2: ask h0 for its partial signature on that request
    io.menu()
    io.sendline("2")
    io.recv_until(b"JSON: ")
    io.sendline(json.dumps({str(i): [hex(v[0]), hex(v[1])] for i, v in tokens.items()}))
    line = io.readline()
    if "Partial signature" not in line:
        raise RuntimeError("request rejected: " + line.strip())
    z1 = int(re.findall(r"0x[0-9a-fA-F]+", line)[1], 16)

    # forge
    _, R, c = signing_parameters(pk, message, requested, tokens)
    z = (gamma * z1
         + c * (lagrange(c0, forged) * shares[c0] + lagrange(c1, forged) * shares[c1])) % ORDER

    if not verify(pk, message, (R, z)):
        raise RuntimeError("local verification failed")
    print("[*] forged signature verifies locally")

    # submit
    io.menu()
    io.sendline("3")
    io.recv_until(b"R (hex): ")
    io.sendline(hex(R))
    io.recv_until(b"z (hex): ")
    io.sendline(hex(z))
    return io.drain()


def probe(args):
    """Connect, listen, then poke with a newline; print exactly what arrives."""
    import time as _t
    s = socket.create_connection((args.host, args.port), timeout=10)
    print(f"[*] connecte a {args.host}:{args.port}")
    chunks, deadline = [], _t.time() + args.wait

    def pump(seconds, label):
        end = _t.time() + seconds
        got = b""
        s.settimeout(1.0)
        while _t.time() < end:
            try:
                c = s.recv(4096)
            except socket.timeout:
                continue
            if not c:
                print(f"[{label}] EOF")
                return got, False
            got += c
        return got, True

    got, alive = pump(args.wait, "passif")
    chunks.append(got)
    print(f"[*] passif : {len(got)} octet(s)")
    if alive and not got:
        print("[*] rien recu, envoi d'un newline de sonde")
        s.sendall(b"\n")
        got2, _ = pump(args.wait, "apres-newline")
        chunks.append(got2)
        print(f"[*] apres sonde : {len(got2)} octet(s)")
    total = b"".join(chunks)
    if total:
        print("---- DEBUT ----")
        print(total.decode(errors="replace"))
        print("---- FIN ----")
    else:
        print("[!] aucun octet recu. L'instance n'est pas (encore) reliee au port.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--probe", action="store_true",
                    help="just connect and dump whatever the service sends")
    ap.add_argument("--wait", type=float, default=10.0,
                    help="seconds to listen in --probe mode (default 10)")
    ap.add_argument("--stall", type=float, default=15.0,
                    help="seconds without data before probing/poking (default 15)")
    ap.add_argument("--retry", type=int, default=0,
                    help="retry N times while the instance is unreachable (default 0)")
    ap.add_argument("--delay", type=float, default=5.0,
                    help="seconds between retries (default 5)")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    if not args.host:
        print(solve(ProcIO([sys.executable, "-u", "challenge.py"], cwd=here)))
        return

    if args.probe:
        probe(args)
        return

    attempts = args.retry + 1
    for n in range(1, attempts + 1):
        try:
            io = SockIO(args.host, args.port)
        except (ConnectionRefusedError, ConnectionResetError,
                ConnectionAbortedError, socket.timeout, OSError) as exc:
            print(f"[!] {args.host}:{args.port} injoignable ({type(exc).__name__})"
                  f" - tentative {n}/{attempts}", file=sys.stderr)
            if n == attempts:
                print("[!] L'instance du challenge est arretee : cliquee sur "
                      "\"Terminer l'instance\" puis relancez-la, et utilisez le "
                      "nouveau nc host port.", file=sys.stderr)
                raise SystemExit(2)
            time.sleep(args.delay)
            continue

        try:
            print(solve(io))
        except EOFError:
            print("[!] le service a ferme la connexion sans rien envoyer", file=sys.stderr)
            raise SystemExit(2)
        return


if __name__ == "__main__":
    main()
