#!/bin/zsh
# Install from this checkout or an extracted archive. Keep private profiles outside the skill.
set -eu
setopt pipefail
src=${0:A:h:h}
home=${CODEX_HOME:-$HOME/.codex}
dest="$home/skills/podcast-cover-kit"
files=(SKILL.md agents/openai.yaml references/styles.md scripts/analyze.swift scripts/export.swift scripts/cover scripts/cover.py scripts/compose.py scripts/export.py scripts/analyze.py scripts/kit_common.py scripts/presets.json scripts/requirements.txt)
typeset -A previous
previous[SKILL.md]=d18813e43ef67b35b344db981be77c89be6282c2
previous[agents/openai.yaml]=07c4969683b09465dfec2f3913c473af737c6acf
previous[scripts/export.swift]=2faaf684dc10f08768816b8ddc5c1712e4e4d272
typeset -A previous2
previous2[SKILL.md]=30afdcb619755efceb2c4c41a16f4756547c0a6b
previous2[agents/openai.yaml]=7c30b741f89f220e371950e10799b8033565ec49
previous2[scripts/export.swift]=4be753bd3b37b38f0bdbbd66ac148efc97da5016
previous2[scripts/analyze.swift]=d745f75686c0c9e69671585a7eebab64aacae4a1
previous2[references/styles.md]=d9023dcd28067bed71554590b07d24c8a5572d55
typeset -A previous21
previous21[SKILL.md]=8676372943cb836545456f29b9a2725b64afc70a
previous21[agents/openai.yaml]=8320e9232b2faa712cff0aa15cf7a60fa28893ed
previous21[scripts/export.swift]=df0079011e8b637f138aac36479cbcb153fe5f85
previous21[scripts/analyze.swift]=d745f75686c0c9e69671585a7eebab64aacae4a1
previous21[references/styles.md]=2b49bd4a5a8d2cd09d624f742b5964048e15b92f
typeset -A previous22
previous22[SKILL.md]=25cff3bdd5f26a438fbe320e5dd9b9a41d82ad1b
previous22[agents/openai.yaml]=3d853ed3c9a790602211b137411ea658c95d3e65
previous22[scripts/export.swift]=9dba02187b10a872a567df5b47fdec3ef5f6f1e6
previous22[scripts/analyze.swift]=d745f75686c0c9e69671585a7eebab64aacae4a1
previous22[references/styles.md]=651953be70d5942a03d87fa306c1e05abee276e0
typeset -A previous23
previous23[SKILL.md]=7099e21301b4387b82ad4397a7f33c4b611d8f67
previous23[agents/openai.yaml]=3e3ccc0c1cddc4ef3e268286a22f7e75256d605a
previous23[scripts/export.swift]=f129a5c0c244acdcd88779913bbd01eb0116a718
previous23[scripts/analyze.swift]=fcacc37dab382759f8031d8a91c1be57213efa74
previous23[references/styles.md]=3b62eb0b0f0a6ea7ea8ac97d1e837e60ddc03147
typeset -A previous231
previous231[SKILL.md]=69036661aa998fcfca67c106aa8243e174b646b6
previous231[agents/openai.yaml]=3e3ccc0c1cddc4ef3e268286a22f7e75256d605a
previous231[scripts/export.swift]=0d7f1318f4ec820e1619689fcf9c236b9aa3be1e
previous231[scripts/analyze.swift]=fcacc37dab382759f8031d8a91c1be57213efa74
previous231[references/styles.md]=b3b4ba6592a303c95334ab3c4ad23a23d6eb3c30
abort() { print -u2 -- "$*"; exit 1; }
[[ -n "$home" && "$home" == /* ]] || abort "请使用绝对路径设置 CODEX_HOME"
for rel in $files; do
    [[ -f "$src/$rel" && ! -L "$src/$rel" ]] || abort "缺少源文件 $rel，请先解压完整安装包"
done
[[ ! -L "$dest" ]] || abort "已有目录是符号链接，请先核对"
for part in agents scripts references assets; do
    [[ ! -L "$dest/$part" ]] || abort "已有子目录是符号链接，请先核对"
done
changed=0
for rel in $files; do
    f="$dest/$rel"
    [[ ! -L "$f" ]] || abort "已有文件是符号链接 $rel"
    if [[ -f "$f" ]]; then
        if cmp -s "$f" "$src/$rel"; then continue; fi
        hash=$(git hash-object --no-filters "$f")
        [[ "$hash" == "${previous[$rel]-}" || "$hash" == "${previous2[$rel]-}" || "$hash" == "${previous21[$rel]-}" || "$hash" == "${previous22[$rel]-}" || "$hash" == "${previous23[$rel]-}" || "$hash" == "${previous231[$rel]-}" ]] ||
            abort "检测到本地修改 $rel，已停止，未覆盖现有版本。"
    elif [[ -e "$f" ]]; then
        abort "现有路径并非普通文件 $rel"
    fi
    changed=1
done
if (( ! changed )); then
    print '2.4.0 已安装，无需重复更新。'
    exit 0
fi
[[ ! -e "$dest/.git" ]] || abort "当前安装由 Git 管理，请在相应仓库中更新。"
mkdir -p "$home/skills"
stage=$(mktemp -d "$home/.cover-kit-stage.XXXXXXXX")
if [[ -d "$dest" ]]; then cp -R "$dest/." "$stage/"; fi
# Only retire the unmodified stock plate in the staged copy. The original stays in the backup.
stock="$stage/assets/preview.png"
if [[ -f "$stock" && ! -L "$stock" && "$(git hash-object --no-filters "$stock")" == 71ede75420d68131c62d561412d20e8392bda58a ]]; then
    rm "$stock"
    rmdir "$stage/assets" 2>/dev/null || true
fi
for rel in $files; do
    mkdir -p "$stage/${rel:h}"
    cp "$src/$rel" "$stage/$rel"
    cmp -s "$src/$rel" "$stage/$rel" || abort "复制失败 $rel"
done
if [[ -d "$dest" ]]; then
    mkdir -p "$home/backups"
    backup=$(mktemp -d "$home/backups/podcast-cover-kit.XXXXXXXX")
    mv "$dest" "$backup/original"
    if ! mv "$stage" "$dest"; then
        if [[ ! -e "$dest" ]]; then mv "$backup/original" "$dest"; fi
        abort "安装失败，请检查备份 $backup"
    fi
    print "已备份原版至 $backup/original"
else
    mv "$stage" "$dest"
fi
for rel in $files; do cmp -s "$src/$rel" "$dest/$rel" || abort "安装核对失败 $rel"; done
print '已安装播客四端封面 2.4.0。在新对话中输入 $podcast-cover-kit。'
