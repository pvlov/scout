
CALL_RECIPE := just_executable() + " --justfile=" + justfile()

OUT_FOLDER := "out"

_default:
	@ just --choose --quiet || :

alias default := _default

[group('examples')]
examples-compile source_file:
	#!/usr/bin/env zsh
	set -e

	ABS_SRC=$(realpath "{{source_file}}")

	PROJECT_ROOT=$(pwd)

	DOCKER_SRC_PATH=${ABS_SRC#"$PROJECT_ROOT/"}

	REL_DIR=$(dirname "$DOCKER_SRC_PATH")
	FILENAME=$(basename "$DOCKER_SRC_PATH" .rs)
	OUT_DIR="{{ OUT_FOLDER }}/$REL_DIR"
	OUT_FILE="$OUT_DIR/$FILENAME"

	mkdir -p "$OUT_DIR"

	docker run --rm \
		--platform linux/amd64 \
		-u "$(id -u):$(id -g)" \
		-v "$PROJECT_ROOT:/app" \
		-w /app \
		rust:alpine \
		rustc "$DOCKER_SRC_PATH" \
		-o "$OUT_FILE" \
		-O \
		-g

	echo -e "Created compiled version in $OUT_FILE"

[group('examples')]
example target:
	{{ CALL_RECIPE }} examples-compile examples/{{ target }}.rs


gen:
	mkdir -p {{ OUT_FOLDER }}
	mkdir -p tmp
	uv run --script scripts/docenizer-amd64.py -i tmp -o {{ OUT_FOLDER }}/x86_64_instructions.json -d tmp
	rm -rf ./tmp
   		
[confirm]
clean:
	rm -rf ./{{ OUT_FOLDER }}
	cargo clean
