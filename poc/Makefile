# PoC 専用入口。ルートの構築・更新・削除ターゲットとは独立。
SHELL := /bin/bash
.DEFAULT_GOAL := help
IMAGE ?= dotfiles-config-poc:local
include tool-versions.mk
export BASE_IMAGE VCSTOOL_VERSION VCS2L_VERSION ANSIBLE_VERSION MISE_VERSION MISE_SHA256
.PHONY: help build test snapshot
help:
	@printf '%s\n' 'make -C poc build (BASE_IMAGE=ubuntu@sha256:... 必須、候補バージョンは tool-versions.mk 参照)' 'make -C poc test (ネットワークなし、ホストマウントなし)' 'make -C poc snapshot (公開リポジトリの固定SHA取得、ネットワークあり)'
build:
	@[[ "$(BASE_IMAGE)" =~ @sha256:[0-9a-f]{64}$ ]] || { echo 'BASE_IMAGE に digest 付き Ubuntu 参照を指定してください' >&2; exit 1; }
	docker build --build-arg BASE_IMAGE --build-arg VCSTOOL_VERSION --build-arg VCS2L_VERSION --build-arg ANSIBLE_VERSION --build-arg MISE_VERSION --build-arg MISE_SHA256 -t "$(IMAGE)" .
test:
	docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --pids-limit 256 "$(IMAGE)"
snapshot:
	docker run --rm --network bridge --cap-drop ALL --security-opt no-new-privileges --pids-limit 256 "$(IMAGE)" python3 snapshot.py
