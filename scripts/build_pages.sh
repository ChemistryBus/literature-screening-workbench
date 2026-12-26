#!/bin/sh
# 重新生成 GitHub Pages 演示站（gh-pages 分支）：中英两个首页（中文为默认）+ 用编造记录建出的演示复核台 + 图片。
# 用法（在仓库根目录）: sh scripts/build_pages.sh
# 说明：演示台的 120 条记录由 examples/make_demo_records.py 生成，全部是编造的；口令是公开的演示口令（见 configs/config_demo.json）。
#       本脚本只更新本地的 gh-pages 分支，不推送。推送后要在 GitHub 仓库的 Settings → Pages 里把来源设为 gh-pages 分支。
set -e
cd "$(dirname "$0")/.."
W=$(mktemp -d)
python3 -I examples/make_demo_records.py --n 120 --out "$W/demo_records.csv"
python3 -I scripts/build_workbench.py --config configs/config_demo.json --records "$W/demo_records.csv" --out "$W/demo.html"
python3 -I tests/make_test_config.py --config configs/config_demo.json --records "$W/demo_records.csv" --out "$W/test.json"
node tests/smoke_generic.mjs "$W/demo.html" "$W/test.json" | tail -1

PAGES="$(pwd)/pages"          # 首页目录：pages/index.html（中文，默认）与 pages/en/index.html（英文）
[ -f "$PAGES/index.html" ] && [ -f "$PAGES/en/index.html" ] || { echo "缺少 $PAGES/index.html 或 $PAGES/en/index.html（演示站首页）"; exit 1; }
# 在一个临时工作目录里准备 gh-pages 分支：第一次建一个没有历史的分支，之后沿用已有分支
if git rev-parse -q --verify gh-pages >/dev/null 2>&1; then
  git worktree add -f "$W/tree" gh-pages
else
  git worktree add -q --detach "$W/tree" main
  ( cd "$W/tree" && git checkout -q --orphan gh-pages && git rm -q -r --cached . )
fi
cd "$W/tree"
find . -mindepth 1 -maxdepth 1 -not -name .git -exec rm -rf {} +
mkdir -p en images shots
cp "$PAGES/index.html" index.html
cp "$PAGES/en/index.html" en/index.html
cp "$W/demo.html" demo.html
cp "$OLDPWD"/images/hero-zh.png "$OLDPWD"/images/hero-en.png "$OLDPWD"/images/prisma-example.png images/
touch .nojekyll
git add -A
git -c user.name="${GIT_AUTHOR_NAME:-ChemistryBus}" -c user.email="${GIT_AUTHOR_EMAIL:-306856809+ChemistryBus@users.noreply.github.com}" commit -q -m "Rebuild the demo site"
cd "$OLDPWD"
git worktree remove --force "$W/tree"
rm -rf "$W"
echo "gh-pages 分支已更新（未推送）。文件："
git ls-tree -r --name-only gh-pages
