#!/usr/bin/env python3
"""Solver for bi0sCTF 'frostyy'  --  FROST2 TS-UF-3 forgery.

The challenge gives us 2 of 4 shares (t=3, n=4), the target message, a
signing request over {h0, h1, c0} and exactly one PSignO call for h0.

The bug is in `challenge.py`:

    if party not in issued or party in ppo_used:
        print("PPO unavailable for that party.")

`ppo_used` is a *per-party* set, so although "one preprocessing token" is
supposed to be the budget, we can collect a token from EVERY honest party.
That is precisely what FROST2's TS-UF-3 attack (Bellare--Crites--Komlo--
Maller--Tessaro--Zhu, CRYPTO'22, Fig. 12) needs:

    (R1,S1) <- PPO(h0)          honest h0
    (R2,S2) <- PPO(h1)          honest h1   <-- should have been refused
    gamma   <- L_h0^{h0,c0,c1} / L_h0^{h0,h1,c0}
    request over {h0,h1,c0} with
        pp(h0) = (R1, S1)
        pp(h1) = (R2, S2)
        pp(c0) = (R1^{gamma-1}/R2, S1^{gamma-1}/S2)             <-- glued token
    z1 <- PSignO(h0, request)
    d  <- H1(vk, request) ;  R <- R1^gamma * S1^{gamma*d} ;  c <- H2(vk, M, R)
    z  <- gamma*z1 + c * (L_c0^{h0,c0,c1}*sk_c0 + L_c1^{h0,c0,c1}*sk_c1)

The forged signature is a valid signature for the signer set {h0,c0,c1},
which the honest parties never signed for --- hence not "trivial".

Usage:
    python3 solve.py                    # local: python3 -u challenge.py
    python3 solve.py --host H --port P  # remote instance
"""
import argparse
import json
import os
import re
import socket
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frost2 import FROST2  # noqa: E402

G, P, Q = FROST2.GENERATOR, FROST2.MODULUS, FROST2.ORDER


# --------------------------------------------------------------------------- #
# faithful copy of frost2.FROST2._lagrange
# --------------------------------------------------------------------------- #
def lagrange(party, signers):
    num = den = 1
    for j in signers:
        if j != party:
            num = num * j % Q
            den = den * (j - party) % Q
    return num * pow(den, -1, Q) % Q


# --------------------------------------------------------------------------- #
# line IO over a subprocess pipe or a TCP socket
# --------------------------------------------------------------------------- #
class IO:
    def __init__(self):
        self.buf = b""
        self.at_prompt = False

    def _read_some(self):
        raise NotImplementedError

    def _write(self, data):
        raise NotImplementedError

    def recv_until(self, marker):
        while marker not in self.buf:
            chunk = self._read_some()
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
        """Read until EOF (the service exits right after printing the flag)."""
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
    def __init__(self, host, port):
        super().__init__()
        self.s = socket.create_connection((host, port), timeout=30)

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
    """Grab a preprocessing token for one honest party (allowed once each)."""
    io.menu()
    io.sendline("1")
    io.recv_until(b"Honest party ID: ")
    io.sendline(str(party))
    line = io.readline()
    nums = re.findall(r"0x[0-9a-fA-F]+", line)
    if len(nums) != 2:
        raise RuntimeError(f"no token for party {party}: {line!r}")
    return (int(nums[0], 16), int(nums[1], 16))


def signing_parameters(pk, message, signers, tokens):
    """Reproduce frost2._signing_parameters without needing a full instance."""
    view = FROST2.__new__(FROST2)
    view.public_key = pk
    view._shares = {i: 0 for i in range(1, 5)}      # only used for id checks
    request = view.make_request(message, signers, tokens)
    d, R, c = view._signing_parameters(request)
    return request, d, R, c


def solve(io):
    prm = parse_banner(io.menu())
    h0, h1 = prm["honest"]
    c0, c1 = prm["corrupt"]
    message, pk, shares = prm["message"], prm["pk"], prm["shares"]

    print(f"[*] honest=({h0},{h1}) corrupt=({c0},{c1})")

    # ---- round 1: a token from EACH honest party (the bug) ----------------
    R1, S1 = get_token(io, h0)
    R2, S2 = get_token(io, h1)

    # ---- "glued" preprocessing token for a corrupted party ---------------
    request_signers = tuple(sorted((h0, h1, c0)))    # what the service expects
    forgery_signers = tuple(sorted((h0, c0, c1)))    # what the forgery will be for
    gamma = lagrange(h0, forgery_signers) * pow(lagrange(h0, request_signers), -1, Q) % Q

    glue = (pow(R1, gamma - 1, P) * pow(R2, -1, P) % P,
            pow(S1, gamma - 1, P) * pow(S2, -1, P) % P)

    tokens = {h0: (R1, S1), h1: (R2, S2), c0: glue}

    # ---- round 2: ask h0 for its partial signature -----------------------
    io.menu()
    io.sendline("2")
    io.recv_until(b"JSON: ")
    io.sendline(json.dumps({str(i): [hex(v[0]), hex(v[1])] for i, v in tokens.items()}))
    line = io.readline()
    print("   ", line.strip())
    if "Partial signature" not in line:
        raise RuntimeError("request rejected")
    nums = re.findall(r"0x[0-9a-fA-F]+", line)
    z1 = int(nums[1], 16)

    # ---- forge ----------------------------------------------------------
    _, d, R, c = signing_parameters(pk, message, request_signers, tokens)
    z = (gamma * z1 + c * (lagrange(c0, forgery_signers) * shares[c0]
                           + lagrange(c1, forgery_signers) * shares[c1])) % Q

    ver = FROST2.__new__(FROST2)
    ver.public_key = pk
    assert ver.verify(message, (R, z)), "local verification failed"
    print("[*] forged signature verifies locally")

    # ---- submit ---------------------------------------------------------
    io.menu()
    io.sendline("3")
    io.recv_until(b"R (hex): ")
    io.sendline(hex(R))
    io.recv_until(b"z (hex): ")
    io.sendline(hex(z))
    return io.drain()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    ap.add_argument("--local", action="store_true")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    if args.host:
        io = SockIO(args.host, args.port)
    else:
        io = ProcIO([sys.executable, "-u", "challenge.py"], cwd=here)

    print(solve(io))


if __name__ == "__main__":
    main()
