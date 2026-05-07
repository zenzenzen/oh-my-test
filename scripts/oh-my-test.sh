#!/usr/bin/env bash

omt-test()  { oh-my-test wrap --style bold-debug -- "$@"; }
omt-ci()    { oh-my-test wrap --style ci --markdown-out "ci-$(date +%s).md" -- "$@"; }
omt-agent() { oh-my-test wrap --style agent -- "$@"; }
