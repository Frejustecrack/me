# frostyy — bi0sCTF (Crypto, 100 pts)

**Énoncé :** « Est-il possible de falsifier une signature FROST2 en tant que leader malveillant avec quelques parties compromises (< seuil) ? »

Oui — c'est exactement l'attaque **TS-UF-3** de Bellare, Crites, Komlo, Maller, Tessaro & Zhu
(*Better than Advertised Security for Non-Interactive Threshold Signatures*, CRYPTO 2022, §5.4 / Fig. 12).

---

## 1. Le schéma

`frost2.py` implémente FROST2 sur un sous-groupe premier de 3071 bits (premier sûr, `g = 2`).
Génération de clé par dealer de confiance : polynôme `f(x) = a0 + a1·x + a2·x²` de degré `t-1 = 2`.

- `sk = f(0) = a0`, `pk = g^a0`
- part `i` : `sk_i = f(i)`
- token de pré-traitement : `pp_i = (R_i, S_i) = (g^{r_i}, g^{s_i})`
- `d = H1(vk, requête)` (binding), `R = Π_i R_i · S_i^d`, `c = H2(vk, M, R)`
- part de signature : `z_i = r_i + d·s_i + c·λ_i^{S}·sk_i`
- vérification : `g^z = R · pk^c`

Les paramètres du challenge : `n = 4`, `t = 3`, 2 parties honnêtes `{h0, h1}`, 2 compromises `{c0, c1}`.

## 2. Les deux bugs du harnais

```python
issued = {i: set() for i in honest}
ppo_used = set()                      # ← un SEUL token au total était l'intention
...
if party not in issued or party in ppo_used:
    print("PPO unavailable for that party.")
```

`ppo_used` est un ensemble **global**, donc il n'autorise qu'**un seul** token. Mais la vraie
restriction attendue (« une seule signature partielle ») est bien appliquée, elle
(`signing_used`). Le message d'erreur parle de *cette* partie, ce qui trahit l'intention
« un token par parti » — et c'est la faille.

Le second bug est le test de « trivialité » :

```python
h  = threshold - len(corrupt)                     # 3 - 2 = 1
S2 = {h0}                                         # parties à qui le leader a demandé
S3 = {i for i in honest if ... token in issued[i]}
trivial = old_message == message and len(S2) >= h and S2 == S3
```

Après une signature partielle réussie, `trivial` est **toujours vrai** (`S2 == S3 == {h0}`).
Pour passer, il faut donc que `S3` contienne l'autre partie honnête — or `S3` est calculé à
partir de `issued`, qui ne contient un token que si on l'a demandé. Il faut donc **les tokens
des deux parties honnêtes** : impossible avec `ppo_used` global, trivial avec `ppo_used`
par-parti. La faille du harnais rend l'attaque TS-UF-3 applicable.

## 3. L'attaque

Notations : ensemble honnête `B = {h0, h1}`, corrompus `C = {c0, c1}`, ensemble demandé
`T = {h0, h1, c0}` (celui que le service impose), ensemble de la **falsification**
`A = {h0, c0, c1}`. `λ_i^{S}` = coefficient de Lagrange de `i` pour l'ensemble `S`.

1. Obtenir un token de **chaque** partie honnête :
   `pp_{h0} = (R1, S1) = (g^{r1}, g^{s1})`, `pp_{h1} = (R2, S2) = (g^{r2}, g^{s2})`.
2. Poser `γ = λ_{h0}^{A} / λ_{h0}^{T} mod q`.
3. Fabriquer un **faux token** pour `c0` (partie corrompue, donc son token est sous notre contrôle) :

   ```
   pp_{c0} = ( R1^{γ-1} · R2^{-1},  S1^{γ-1} · S2^{-1} )
   ```
4. Envoyer la requête sur `T` avec ces trois tokens et récupérer `z_1 = PSignO(h0, req)`.
5. Le leader calcule `d`, puis

   ```
   R_T = R1·R2^d · (R1^{γ-1}R2^{-1})·(S1^{γ-1}S2^{-1})^d = R1^γ · S1^{γd}
   c   = H2(vk, M, R_T)
   z   = γ·z_1 + c·( λ_{c0}^{A}·sk_{c0} + λ_{c1}^{A}·sk_{c1} )
   ```

### Pourquoi ça marche

La part honnête vérifie `g^{z_1} = R1·S1^d · vk_{h0}^{λ_{h0}^{T}·c}`. En élevant à `γ` :

```
g^{γz_1} = (R1^γ S1^{γd}) · vk_{h0}^{γ·λ_{h0}^{T}·c}
         = R_T           · vk_{h0}^{λ_{h0}^{A}·c}      car γ·λ_{h0}^{T} = λ_{h0}^{A}
```

Et les deux parts des corrompus ajoutent `c·(λ_{c0}^{A} sk_{c0} + λ_{c1}^{A} sk_{c1})`. Au total
l'exposant de `vk = g^{a0}` vaut `c·Σ_{i∈A} λ_i^{A} f(i) = c·f(0) = c·a0`, donc

```
g^z = R_T · pk^c      ✔
```

La signature est valide pour l'ensemble `A = {h0, c0, c1}`, que les honnêtes n'ont **jamais**
signé — exactement ce que TS-UF-3 interdit. Le contrôle `trivial` voit
`S2 = {h0} ≠ S3 = {h0, h1}` et laisse passer : **flag**.

## 4. Le solveur

```bash
python3 solve.py --local                       # contre python3 -u challenge.py
python3 solve.py --host 3.111.13.29 --port 38673
```

Le script reproduit fidèlement `_lagrange`, `_signing_parameters` et `verify`, vérifie la
falsification **en local** avant de l'envoyer, puis affiche le flag.

Résultat contre une instance locale (flag factice dans `challenge.py`) :

```
[*] honest=(3,1) corrupt=(2,4)
    Partial signature: R=0xdba044ef…, z=0x7955eb44…
[*] forged signature verifies locally
bi0sCTF{REDACTED}
```

Les rotations de `honest`/`corrupt` sont aléatoires à chaque connexion : le solveur lit le
banner, donc aucune hypothèse sur l'affectation des indices.

## 5. Correctif

- `ppo_used` → `issued` (un token par parti, pas un au total) — et surtout refuser toute
  requête dont un token n'a pas été émis pour le parti concerné.
- `trivial` doit tester **toutes** les requêtes possibles, pas seulement celle qui a répondu ;
  autrement dit comparer `S3` à l'ensemble des tokens honnêtes **utilisables**, pas à ceux
  effectivement consommés. C'est le sens de TS-UF-3 : une signature est triviale si chaque
  honnête du signer set a répondu **ou** si son token n'est pas celui émis.
