#!/bin/zsh
# 플러그인 없이 수동 설치: ~/.claude 아래에 스킬·에이전트를 복사한다.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
mkdir -p ~/.claude/skills ~/.claude/agents
cp -R "$D/skills/seo-full-audit" ~/.claude/skills/
cp "$D"/agents/seo-*-auditor.md ~/.claude/agents/
echo "설치 완료: ~/.claude/skills/seo-full-audit, ~/.claude/agents/seo-*-auditor.md (Claude Code 재시작)"
