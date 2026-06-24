#!/usr/bin/env python3
"""Focused tests for resource-name validation in terraform_import.py.

Covers valid names, hyphenated names (rejected), and CSV-driven import
handling per the $40 bounty requirements.

Usage:
    python tools/test_terraform_import_validation.py
"""

import csv
import io
import os
import sys
import tempfile
from pathlib import Path

# Ensure the tools directory is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from terraform_import import validate_resource_name, ResourceToImport


def test_valid_name_underscore_separated():
    """Valid Terraform names (lowercase + underscores) pass validation."""
    validate_resource_name("my_resource", "aws_instance")  # no raise
    validate_resource_name("web_server_01", "aws_lb")  # no raise
    validate_resource_name("a", "aws_vpc")  # single char ok
    print("  [PASS] test_valid_name_underscore_separated")


def test_hyphenated_name_rejected():
    """Hyphenated resource names raise ValueError with clear message."""
    try:
        validate_resource_name("my-resource", "aws_instance")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        msg = str(e)
        assert "my-resource" in msg
        assert "aws_instance" in msg
        assert "underscores instead of hyphens" in msg
    print("  [PASS] test_hyphenated_name_rejected")


def test_empty_name_rejected():
    """Empty resource name raises ValueError."""
    try:
        validate_resource_name("", "aws_instance")
        assert False
    except ValueError as e:
        assert "must not be empty" in str(e)
    print("  [PASS] test_empty_name_rejected")


def test_uppercase_name_rejected():
    """Uppercase letters in resource name are rejected."""
    try:
        validate_resource_name("MyResource", "aws_instance")
        assert False
    except ValueError:
        pass
    print("  [PASS] test_uppercase_name_rejected")


def test_dot_name_rejected():
    """Dots in resource name are rejected."""
    try:
        validate_resource_name("my.resource", "aws_instance")
        assert False
    except ValueError:
        pass
    print("  [PASS] test_dot_name_rejected")


def test_csv_driven_import_valid_and_invalid_names():
    """CSV with mixed valid/invalid names: valid imported, invalid skipped."""
    csv_data = io.StringIO(
        "type,name,id\n"
        "aws_instance,web_server,ws-001\n"
        "aws_lb,bad-name,lb-002\n"
        "aws_vpc,valid_vpc,vpc-003\n"
        "aws_subnet,also.bad,sn-004\n"
    )

    reader = csv.DictReader(csv_data)
    valid_resources = []
    skipped = 0
    for row in reader:
        rtype = row.get("type", "")
        rname = row.get("name", "")
        rid = row.get("id", "")
        try:
            validate_resource_name(rname, rtype)
            valid_resources.append(ResourceToImport(
                resource_type=rtype, resource_name=rname, resource_id=rid
            ))
        except ValueError:
            skipped += 1

    assert len(valid_resources) == 2  # web_server + valid_vpc
    assert skipped == 2  # bad-name + also.bad
    print("  [PASS] test_csv_driven_import_valid_and_invalid_names")


def test_generate_script_uses_valid_names():
    """Script generation preserves valid names (regression check)."""
    from terraform_import import TerraformImporter

    with tempfile.TemporaryDirectory() as td:
        importer = TerraformImporter(state_dir=td)

        resources = [
            ResourceToImport(
                resource_type="aws_instance",
                resource_name="web_server",
                resource_id="i-abc123",
            ),
            ResourceToImport(
                resource_type="aws_s3_bucket",
                resource_name="data_bucket",
                resource_id="my-bucket",
            ),
        ]

        script_path = Path(td) / "import.sh"
        importer.generate_import_script(resources, str(script_path))

        assert script_path.is_file()
        body = script_path.read_text()
        assert "aws_instance.web_server" in body
        assert "aws_s3_bucket.data_bucket" in body
    print("  [PASS] test_generate_script_uses_valid_names")


def test_dry_run_shows_invalid_name_as_failed():
    """During a real import (non-dry-run), invalid names fail with error."""
    from terraform_import import TerraformImporter

    with tempfile.TemporaryDirectory() as td:
        # Create a minimal terraform binary mock
        terraform_bin = Path(td) / "terraform"
        terraform_bin.write_text("#!/bin/bash\necho 'fake terraform'\n")
        terraform_bin.chmod(0o755)

        importer = TerraformImporter(state_dir=td, terraform_binary=str(terraform_bin))

        resource = ResourceToImport(
            resource_type="aws_instance",
            resource_name="bad-name",
            resource_id="i-123",
        )

        result = importer.import_resource(resource)
        assert result is False  # should fail validation, not reach terraform
        assert len(importer.results) == 1
        assert importer.results[0]["status"] == "failed"
        assert "invalid characters" in importer.results[0]["error"]
    print("  [PASS] test_dry_run_shows_invalid_name_as_failed")


if __name__ == "__main__":
    print("Running terraform_import validation tests...\n")
    test_valid_name_underscore_separated()
    test_hyphenated_name_rejected()
    test_empty_name_rejected()
    test_uppercase_name_rejected()
    test_dot_name_rejected()
    test_csv_driven_import_valid_and_invalid_names()
    test_generate_script_uses_valid_names()
    test_dry_run_shows_invalid_name_as_failed()
    print(f"\n  All 8 validation tests passed [OK]\n")
