#!/bin/sh
# Runs once before n8n starts: imports the SMTP credential and the workflow, then publishes
# (activates) the workflow so its production webhook URL answers.
set -e
n8n import:credentials --input=/import/credentials.json
n8n import:workflow --input=/import/workflows/recruitment.json
n8n publish:workflow --id=recruitFlow00001
echo "n8n workflow imported and published"
