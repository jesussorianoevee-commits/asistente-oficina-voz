#!/usr/bin/env bash
# Pone a cualquier agente en contexto. Solo lectura. Uso: scripts/contexto.sh
# Muestra ramas, PRs, cambios desde tu ultima corrida y el estado del contrato.
set -u
cd "$(git rev-parse --show-toplevel)"
git fetch -q origin '+refs/heads/*:refs/remotes/origin/*' --prune 2>/dev/null || echo "(sin red: usando lo ultimo descargado)"
marca=.git/contexto-ultima; ultima=$(cat "$marca" 2>/dev/null || echo "2 days ago")

echo "== Ramas (commits por delante de main · ultimo cambio) =="
for b in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin | sed 's#^origin/##' | grep -v -e '^HEAD$' -e '^origin$' -e '^main$'); do
  printf '%-30s +%-3s %s\n' "$b" "$(git rev-list --count origin/main..origin/$b)" "$(git log -1 --format='%cr · %an · %s' origin/$b)"
done

echo; echo "== Commits nuevos desde tu ultima corrida ($ultima) =="
git log --remotes --since="$ultima" --format='%h %<(24,trunc)%D %an: %s' | head -30

echo; echo "== PRs abiertos =="
gh api 'repos/{owner}/{repo}/pulls?state=open' --jq '.[]|"#\(.number) \(.head.ref) -> \(.title)"' 2>/dev/null || echo "(gh no disponible)"

echo; echo "== Contrato =="
python3 contracts/check_examples.py 2>&1 | tail -3
[ -f docs/estado.md ] && { echo; echo "== docs/estado.md (primeras lineas) =="; head -20 docs/estado.md; }
date -Iseconds > "$marca"
