# frostyy — bi0sCTF (Crypto, 100 pts)

Falsification d'une signature de seuil **FROST2** par un leader malveillant
disposant de moins de `t` parts (`t=3`, `n=4`, 2 parts compromises).

- [`WRITEUP.md`](WRITEUP.md) — analyse complète et démonstration.
- [`solve.py`](solve.py) — solveur (`--local` ou `--host H --port P`).
- `challenge.py`, `frost2.py` — fichiers du challenge.

En résumé : le harnais n'autorise qu'**un seul** appel `PPO` (`ppo_used` global), mais son
test de « trivialité » (`S2 == S3`) exige qu'une **seconde** partie honnête ait répondu.
Contourner ce paradoxe n'est possible qu'en récupérant un token par partie honnête ; c'est
précisément le scénario `TS-UF-3` (Bellare et al., CRYPTO'22) : avec `γ = λ_h0^A / λ_h0^T`,
on colle les tokens de deux honnêtes dans un faux token pour un corrompu, on combine la part
honnête multipliée par `γ` avec les deux parts compromises, et on obtient une signature
valide pour `{h0, c0, c1}` — un ensemble que personne n'a signé.
