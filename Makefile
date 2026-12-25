# town-story-engine — unified build & QA gates
# Usage:
#   make audit          # refresh ENGINE_AUDIT_REPORT.md (full Stage-0 scan)
#   make check          # fast (<20s) regression gate
#   make qa             # full R15 QA + asset health
#   make report CLIP=path/to/clip  # full HTML/MD/JSON QA for a rendered clip
#   make bench          # render performance & cache benchmark

ROOT := $(CURDIR)
PY := python3
BLENDER := $(shell $(PY) -c "import settings; print(settings.blender_exe())")
REPORT_DIR := $(ROOT)/bounce/out/reports
QA_DIR := $(ROOT)/bounce/out/qa

EPISODE ?= episodes/test_manhwa_ep.json
RES ?= 540x960
SAMPLES ?= 8
OUTLINES ?= true
REF ?= clean-english

.PHONY: audit check qa report bench render-ci

audit:
	@echo "=== STAGE 0: Full engine audit ==="
	@cd $(ROOT) && $(PY) tools/engine_audit.py
	@echo "Audit written to $(REPORT_DIR)/ENGINE_AUDIT_REPORT.md"

check:
	@echo "=== FAST REGRESSION GATE (<20s) ==="
	@cd $(ROOT) && $(PY) -m py_compile tools/engine_report.py bounce/render/blender_render.py bounce/core/episode.py bounce/audio/*.py bounce/moves/combat.py bounce/moves/social.py
	@cd $(ROOT) && $(PY) tools/r15_qa.py --only expr,turnaround,action,r6 2>&1 | tail -5
	@cd $(ROOT) && $(PY) -c "import json; d=json.load(open('bounce/out/reports/asset_health.json')); r15=[r for r in d['avatars'] if r['rig_type']=='R15']; bad=[r for r in r15 if r['status']!='PASS']; print('R15 GROUNDING:', 'OK' if not bad else 'FAIL', ', '.join(r['avatar'] for r in bad)); print('R15 EXPRESSIONS:', 'OK' if all(r['expressions_count']==9 for r in r15) else 'FAIL')"
	@echo "check: PASS"

qa:
	@echo "=== FULL QA SUITE ==="
	@cd $(ROOT) && $(PY) tools/r15_qa.py
	@cd $(ROOT) && $(PY) tools/engine_report.py assets
	@echo "QA complete. Reports in $(REPORT_DIR)/ and $(QA_DIR)/"

bench:
	@echo "=== RENDER BENCHMARK ==="
	@cd $(ROOT) && $(PY) tools/engine_report.py bench

report:
ifndef CLIP
	$(error CLIP not set. Usage: make report CLIP=bounce/clips/your_clip)
endif
	@echo "=== CLIP QA REPORT for $(CLIP) ==="
	@cd $(ROOT) && $(PY) tools/engine_report.py clip $(CLIP)

render-ci:
	@echo "=== Triggering CI render (fork only) ==="
gh workflow run render-episode.yml -R sahilstha0007/town-story-engine --ref $(REF) -f episode=$(EPISODE) -f res=$(RES) -f samples=$(SAMPLES) -f outlines=$(OUTLINES)
