.PHONY: validate generate gen-models gen-browser sim-assets sim-nav gen-cad gen-drawings gen-docs check check-model check-cad test test-py test-rust test-docs test-accept test-sim pack pack-accept pack-test docs docs-test docs-test-quick serve site photos journey-test

RUN := uv run --frozen

# Check the sources: schema, references, configurations
validate:
	$(RUN) python tools/validate.py

# Rebuild every derived file from hardware/robot.yaml, hardware/cad, hardware/bom.csv and hardware/assembly
generate:
	$(RUN) python tools/gen_mjcf.py
	$(RUN) python tools/gen_browser.py
	$(RUN) python tools/gen_cad.py
	$(RUN) python tools/gen_drawings.py
	$(RUN) python tools/gen_docs_data.py

# Write simulation/generated: an MJCF and a URDF file per configuration
gen-models:
	$(RUN) python tools/gen_mjcf.py

# The scenes of the browser simulation in simulation/browser/generated: the generated robot in the warehouse and in the scanned office
gen-browser:
	$(RUN) python tools/gen_browser.py

# STEP, STL and the two web models; a file that would show the same model is not rewritten
gen-cad:
	$(RUN) python tools/gen_cad.py

# Workshop drawings, an SVG for each and a DXF for each flat plate; the site serves them from hardware/generated/drawings
gen-drawings:
	$(RUN) python tools/gen_drawings.py

# Data and downloads of the site, and the key numbers and the cost table in README.md; copies the CAD files, so it comes after gen-cad
gen-docs:
	$(RUN) python tools/gen_docs_data.py

# Fail if a derived file is stale or a source is invalid
check:
	$(RUN) python tools/check.py

# Load the generated models in MuJoCo and compare them with the v0 simulation
check-model:
	$(RUN) python tools/check_model.py

# Read the CAD files back and compare them with the sources and the part list
check-cad:
	$(RUN) python tools/check_cad.py

test: test-py test-rust test-docs

test-py:
	$(RUN) pytest -q --ignore tools/tests/test_accept.py

test-rust:
	cd software && cargo test --workspace

# The scripts of the site that need no browser and no npm packages
test-docs:
	cd docs && node --test tests/*.test.ts

# One change to a source reaches every file that depends on it, and no other
test-accept:
	$(RUN) pytest -q tools/tests/test_accept.py

# Compare the simulation with the results that the v0 simulation has for revision K5. Two tests at a time; SIM_JOBS=1 for one
test-sim:
	$(RUN) pytest -q simulation/tests

# A page about the robot as it is described, in packs/ (not in git). CHANGE=<file> puts a changed copy next to it, see simulation/changes.
# FAST=1 leaves out pictures and films. The packages of the site are for the 3D view
pack: docs/node_modules/.package-lock.json
	$(RUN) python tools/pack.py $(if $(CHANGE),"$(CHANGE)") $(if $(FAST),--fast)

# Write a change into hardware/. It commits nothing
pack-accept:
	$(RUN) python tools/pack.py --accept $(if $(CHANGE),"$(CHANGE)")

# Open every pack in packs/ in headless Chromium; run make pack first
pack-test: docs/node_modules/.package-lock.json
	cd docs && npx playwright test -c packs/playwright.config.ts

# The site, with the Rust API reference in api/. The hashes in _headers come last, because they cover every page
docs: docs/node_modules/.package-lock.json
	cd docs && npm run build
	cd software && cargo doc --workspace --no-deps && cp -r target/doc ../docs/dist/api
	cd docs && node scripts/rustdoc.mjs && npm run headers

# npm writes this file last, so it is newer than the lock file only after a complete install
docs/node_modules/.package-lock.json: docs/package-lock.json
	cd docs && npm ci
	@touch $@

docs/dist/_headers:
	@echo "docs/dist is missing: run make docs" >&2; exit 1

# The same site with two example modules, for docs/tests/modules.spec.ts: the robot has no module that can be selected yet
.example-site/docs/dist/_headers: docs/dist/_headers tools/tests/example_modules.py
	$(RUN) python tools/tests/example_modules.py .example-site
	ln -s ../../docs/node_modules .example-site/docs/node_modules
	cd .example-site/docs && npm run build

# Open the built site in Chromium; run make docs first. PORT=<free port> is optional. Chromium comes from: cd docs && npx playwright install chromium
# SHARD=1/10 runs only the first of ten parts: the CI runs the ten at the same time
docs-test: docs/node_modules/.package-lock.json .example-site/docs/dist/_headers
	cd docs && npx playwright test $(if $(SHARD),--fully-parallel --shard=$(SHARD))

# While iterating: only the specs for what changed (docs/scripts/quick.mjs), on desktop. SPECS=build,motor-test names them. Run make docs first.
docs-test-quick: docs/node_modules/.package-lock.json
	@args="$$(cd docs && node scripts/quick.mjs)" || exit $$?; \
	if [ -z "$$args" ]; then exit 0; fi; \
	case "$$args" in *modules*) $(MAKE) -s .example-site/docs/dist/_headers;; esac; \
	cd docs && eval "npx playwright test $$args"

# The whole journey on http://127.0.0.1:8140. Builds the docs first if docs/dist is missing or older than what it is made from.
# The main site comes from $ONIRIK_SITE_DIR (default: the folder site beside this repository). SERVE_ARGS="--port 8141" changes the port.
serve:
	@if [ ! -f docs/dist/_headers ] || [ -n "$$(find docs/src docs/public docs/scripts docs/astro.config.mjs docs/package.json docs/package-lock.json hardware/generated/drawings simulation/browser software -path software/target -prune -o -path simulation/browser/navwasm/target -prune -o -type f -newer docs/dist/_headers -print -quit 2>/dev/null)" ]; then \
		echo "docs/dist is missing or stale: running make docs"; \
		$(MAKE) docs || echo "make docs failed: /robot/ may be missing or old" >&2; \
	fi
	python3 tools/serve.py $(SERVE_ARGS)

# The landing page and /robot/ in one folder, dist-site/, ready to upload: docs/README.md says how. It uploads nothing.
# It gets the scan of the office for the browser simulation (sim-assets), which is not in git either.
# It stops first if a build photo is missing, because the photos are not in git and the pages leave out a missing one without an error:
# `make photos` gets them
site:
	$(RUN) python tools/build_site.py --photos
	$(MAKE) sim-assets
	$(MAKE) docs
	$(RUN) python tools/build_site.py

# The photos of the build guide, which are not in git: copy them (27 MB) from the private repository onirik-labs/onirik-v0-photos into
# docs/src/photos/build, at the commit that tools/get_photos.py names. Needs read access to it. PHOTOS_REPO=<address> takes them from another place
photos:
	$(RUN) python tools/get_photos.py

# Click through the journey against the real server, on a free port (never 8140). Without the main site the landing steps are skipped
journey-test: docs/node_modules/.package-lock.json
	@test -f docs/dist/_headers || { echo "docs/dist is missing: run make docs" >&2; exit 1; }
	cd docs && npx playwright test -c journey/playwright.config.ts

# The scan of the office for the browser simulation: download it (198 MB, its SHA-256 checked), and write simulation/browser/assets/office.spz
# with Spark's encoder (Node, docs/node_modules). Not in git; without it the site builds without the office. `office.py world` writes
# simulation/assets/office/world.json again, which is committed
sim-assets: docs/node_modules/.package-lock.json
	$(RUN) python simulation/browser/office.py fetch
	$(RUN) python simulation/browser/office.py splat

# nav-rs for the browser: simulation/browser/onirik_nav.wasm, which is in git. Needs the Rust target wasm32-unknown-unknown
sim-nav:
	simulation/browser/navwasm/build.sh

