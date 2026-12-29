#!/usr/bin/env python3
"""Check protocol inventory, reviewed contracts and original source anchors."""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True

from upstream import COMMIT, FILE_COUNT, HELPERS, SCHEMAS, from_directory, from_history, require, source_range, validate
import adjacent
import callbacks
import context_calls
import delivery
import dto
import member_scope
import readers
import replay
import schema
import sdk_errors
import server_calls
import surface
import telemetry
import templates
import vss
import vss_payload
import wire

ROOT = Path(__file__).resolve().parent

# Keep production policy dependencies explicit and separate from model
# composition. Every dependency must be a proved library.
PRODUCTION_DEPS = {
    "interpolation_policy": ["//syntax_rules"],
    "json_fragments": ["//syntax_rules"],
    "json_encoding": ["//syntax_rules"],
    "index_binding": ["//syntax_rules"],
    "collection_path": ["//syntax_rules"],
    "json_member": ["//syntax_rules"],
    "template_projection": ["//syntax_rules"],
    "lex_identifier": ["//syntax_rules"],
    "lex_primary": ["//syntax_rules"],
    "lex_characters": ["//syntax_rules"],
    "issue_prefix": ["//stream_rules"],
    "issue_policy": ["//record_rules"],
    "preparation_policy": ["//archive_rules", "//record_rules"],
    "workflow_admission": ["//workflow_rules"],
    "node_deadline": ["//child_rules"],
    "marker_limits": ["//command_rules", "//stream_rules"],
    "context_segment": ["//command_rules"],
    "docker_port_policy": ["//resource_rules"],
    "input_fields": ["//manifest_rules"],
    "input_scope": ["//manifest_rules"],
    "input_warning_policy": ["//manifest_rules"],
    "output_keys": ["//manifest_rules"],
    "metadata_scope": ["//manifest_rules"],
    "docker_entries": ["//manifest_rules"],
    "composite_keys": ["//manifest_rules"],
    "composite_shape": ["//manifest_rules"],
    "script_projection": ["//outcome_rules"],
    "manifest_keys": ["//manifest_rules"],
    "manifest_membership": ["//manifest_rules"],
    "hook_schedule": ["//workflow_rules", "//outcome_rules"],
    "event_encoding": ["//workflow_rules"],
    "action_identity": ["//workflow_rules"],
    "environment_buffer": ["//workflow_rules"],
    "command_routing": ["//command_rules"],
    "issue_projection": ["//record_rules"],
    "job_volume": ["//container_rules"],
    "job_alias": ["//container_rules"],
    "results_delivery": ["//wire_rules"],
    "github_setup": ["//hosted_rules"],
    "job_projection": ["//container_rules"],
    "template_paths": ["//container_rules"],
    "feed_policy": ["//stream_rules"],
    "feed_open": ["//endpoint_rules"],
    "raw_consumers": ["//service_rules", "//policy"],
    "raw_entity": ["//wire_rules", "//policy"],
    "runner_fields": ["//workflow_rules"],
    "tool_search": ["//workflow_rules"],
    "lease_fault": ["//service_rules"],
    "lease_reader": ["//policy"],
    "lease_policy": ["//service_rules", "//backoff_rules"],
    "runner_connect": ["//backoff_rules"],
    "completion_control": ["//service_rules"],
    "completion_types": ["//exception_rules"],
    "script_policy": ["//workflow_rules"],
    "run_defaults": ["//workflow_rules"],
    "queue_retry": ["//backoff_rules"],
    "recovery_record": ["//record_rules"],
    "recovery_policy": ["//endpoint_rules", "//record_rules"],
    "update_mock": ["//identity_rules"],
    "tracking_policy": ["//child_rules", "//workflow_rules"],
    "signal_policy": ["//child_rules"],
    "plugin_values": ["//identity_rules"],
    "plugin_service": ["//endpoint_rules"],
    "registration_write_policy": ["//identity_rules"],
    "registration_pool_policy": ["//identity_rules"],
    "uses_policy": ["//manifest_rules"],
    "path_policy": ["//child_rules"],
    "action_files": ["//manifest_rules"],
    "renewal_policy": ["//identity_rules", "//boundary"],
    "docker_version": ["//container_rules"],
    "docker_cgroup": ["//container_rules"],
    "command_properties": ["//command_rules"],
    "workspace_policy": ["//resource_rules"],
    "registry_image": ["//registry_rules"],
    "container_projection": ["//resource_rules"],
    "service_policy": ["//backoff_rules", "//resource_rules"],
    "container_template": ["//identity_rules"],
    "continue_policy": ["//outcome_rules"],
    "expression_dictionary": ["//syntax_rules"],
    "container_setup": ["//outcome_rules"],
    "workspace_command": ["//identity_rules"],
    "composite_cancellation": ["//outcome_rules"],
    "input_policy": ["//manifest_rules"],
    "step_publication": ["//outcome_rules"],
    "action_mounts": ["//container_rules"],
    "snapshot_preflight": ["//identity_rules"],
    "snapshot_condition": ["//outcome_rules"],
    "subject_order": ["//record_rules"],
    "subject_digest": ["//record_rules"],
    "subject_scheme": ["//record_rules"],
    "subject_files": ["//identity_rules"],
    "format_policy": ["//syntax_rules"],
    "expression_tree": ["//syntax_rules"],
    "expression_order": ["//syntax_rules"],
    "expression_limits": ["//syntax_rules"],
    "expression_calls": ["//syntax_rules", "//outcome_rules"],
    "output_map": ["//outcome_rules"],
    "archive_layout": ["//archive_rules"],
    "step_policy": ["//record_rules"],
    "action_records": ["//archive_rules"],
    "action_failures": ["//archive_rules"],
    "resolution_policy": ["//archive_rules", "//identity_rules"],
    "telemetry_policy": ["//wire_rules"],
    "command_history": ["//command_rules"],
    "manifest_policy": ["//manifest_rules"],
    "comparison_policy": ["//identity_rules"],
    "hook_policy": ["//container_rules"],
    "console_policy": ["//stream_rules"],
    "manifest_scalars": ["//manifest_rules"],
    "yaml_numbers": ["//syntax_rules"],
    "type_tags": ["//workflow_rules"],
    "logical_values": ["//syntax_rules"],
    "json_units": ["//syntax_rules"],
    "container_fields": ["//container_rules", "//boundary", "//workflow_rules"],
    "tar_boundary": ["//archive_rules"],
    "record_fields": ["//record_rules"],
    "stream_delivery": ["//stream_rules"],
    "background_policy": ["//workflow_rules"],
    "process_arguments": ["//workflow_rules", "//boundary", "//stream_rules"],
    "installation_input": ["//boundary", "//identity_rules"],
    "background_plan": ["//record_rules"],
    "process_policy": ["//policy"],
    "transport_input": ["//boundary"],
    "variable_secrets": ["//command_rules", "//workflow_rules"],
    "http_policy": ["//policy", "//service_rules"],
    "refresh_policy": ["//wire_rules"],
    "exception_policy": ["//exception_rules"],
    "session_request": ["//wire_rules"],
    "broker_creation": ["//identity_rules", "//policy"],
    "log_pages": ["//wire_rules"],
    "broker_trial": ["//identity_rules"],
    "settings": ["//identity_rules"],
    "request_priority": ["//backoff_rules"],
    "oauth": ["//wire_rules"],
    "sdk_retries": ["//archive_rules", "//backoff_rules"],
    "sdk_network": ["//backoff_rules"],
    "registration_forms": ["//wire_rules"],
    "matcher_output": ["//matcher_rules"],
    "issue_metadata": ["//record_rules"],
    "matcher_state": ["//matcher_rules"],
    "mask_encoders": ["//command_rules"],
    "poll_failures": ["//policy", "//wire_rules"],
    "mask_policy": ["//workflow_rules", "//outcome_rules"],
    "startup": ["//workflow_rules"],
    "step_names": ["//command_rules"],
    "child_environment": ["//child_rules", "//workflow_rules"],
    "action_runtime": ["//manifest_rules", "//workflow_rules"],
    "redaction": ["//command_rules"],
    "command_files": ["//command_rules", "//file_rules"],
    "commands": ["//command_rules"],
    "polling": ["//policy", "//wire_rules"],
    "job_outcomes": ["//outcome_rules"],
    "job_conditions": ["//outcome_rules"],
    "job_tokens": ["//syntax_rules"],
    "hosting": ["//hosted_rules"],
    "bindings": ["//endpoint_rules"],
    "controller": ["//policy", "//wire_rules"],
    "flow": ["//backoff_rules", "//endpoint_rules", "//policy", "//service_rules"],
    "job_access": ["//archive_rules", "//child_rules", "//identity_rules", "//registry_rules", "//resource_rules"],
    "queue_patch": ["//wire_rules"],
}
MODEL_DEPS = {
    "dap_literal": ["lex_characters"],
    "dap_arguments": ["dap_literal"],
    "dap_repl": ["dap_arguments", "dap_evaluate"],
    "hook_switch": ["container_setup", "input_paths"],
    "raw_pipeline": ["routes", "uploads", "challenge_step", "handler_deadline"],
    "access_refresh": ["access_mappings", "cache_mapping"],
    "cache_commit": ["cache_access", "definition_cache", "exchange"],
    "service_xml": ["cache_definition"],
    "mapping_xml": ["access_refresh", "cache_header", "cache_mapping", "access_mappings"],
    "cache_discovery": ["cache_commit", "connection_request"],
    "token_subject": ["subject_scan"],
    "token_validation": ["token_subject", "oauth"],
    "token_seed": ["oauth"],
    "challenge_headers": ["step_messages", "poll_failures", "transport"],
    "challenge_step": ["poll_failures", "transport", "headers"],
    "challenge_finish": ["challenge_step", "service_error"],
    "action_lookahead": ["resolution_events", "resolution_policy"],
    "action_batch": ["resolution_policy"],
    "token_replay": ["oauth", "token_validation"],
    "lease_overlap": ["jobs", "flow", "completion_control"],
    "cache_load": ["cache_access", "server_map"],
    "cache_probe": ["definition_cache", "cache_load"],
    "cache_header": ["cache_load"],
    "cache_mapping": ["cache_header", "access_mappings"],
    "cache_definition": ["cache_mapping"],
    "trace_sink": ["plugin_values", "command_debug", "template_location"],
    "trace_buffer": ["trace_sink"],
    "trace_code": ["trace_buffer", "trace_sink"],
    "trace_delivery": ["fields", "record_modes", "record_replay", "trace_code"],
    "monitor_socket": ["handoff"],
    "monitor_writes": ["handoff"],
    "monitor_pair": ["monitor_writes", "record_fields"],
    "notifier_address": ["pipe_word"],
    "notifier_record": ["handoff", "pipe_word"],
    "notifier_stream": ["handoff", "notifier_record"],
    "notifier_channel": ["handoff"],
    "notifier_lifetime": ["handoff"],
    "handler_deadline": ["transport"],
    "handler_options": ["headers"],
    "handler_buffers": ["sdk_buffer"],
    "handler_factory": ["transport"],
    "handler_locales": ["headers"],
    "handler_products": ["identity"],
    "docker_output": ["container_engine"],
    "docker_volume": ["container_fields"],
    "docker_flags": ["job_proxy", "docker_option"],
    "action_details": ["step_origin"],
    "script_body": ["command_debug"],
    "script_details": ["step_origin", "script_title", "script_policy", "action_details"],
    "detail_stage": ["step_origin", "action_runtime"],
    "detail_output": ["redaction", "log_pages", "queue_admission"],
    "pipe_word": ["handoff"],
    "pipe_sender": ["handoff"],
    "pipe_reader": ["handoff"],
    "pipe_trace": ["pipe_reader"],
    "pipe_frame": ["pipe_reader", "pipe_trace"],
    "pipe_handshake": ["completion", "handoff", "pipe_frame", "pipe_reader"],
    "pipe_wait": ["dispatch_start", "pipe_sender"],
    "dequeue_clock": ["queue_shutdown", "timeline_pass"],
    "dequeue_pass": ["queue_shutdown", "dequeue_clock", "reporting", "console_policy", "timeline_pass"],
    "upload_catalog": ["api_version", "file_upload", "locations"],
    "upload_entry": ["file_upload"],
    "upload_transfer": ["api_version", "artifacts", "file_upload", "upload_entry", "upload_catalog"],
    "oauth_diagnostic": ["oauth"],
    "validation_route": ["oauth_diagnostic", "registration"],
    "validation_result": ["sessions", "validation_route", "oauth_diagnostic"],
    "manifest_bridge": ["template_methods"],
    "manifest_result": ["manifest_equality", "shadow_dictionary", "shadow_list", "shadow_scalar"],
    "manifest_observer": ["comparison_policy", "manifest_equality", "template_methods"],
    "upload_item": ["upload_prefix", "query_fields"],
    "transfer_batch": ["file_download", "upload_attempts"],
    "transfer_events": ["upload_attempts", "file_download"],
    "shadow_scalar": ["snapshot_compare"],
    "shadow_dictionary": ["shadow_scalar"],
    "shadow_list": ["shadow_scalar"],
    "shadow_container": ["shadow_scalar"],
    "shadow_services": ["shadow_container", "shadow_scalar"],
    "shadow_method": ["template_methods", "snapshot_compare", "shadow_container", "shadow_services"],
    "shadow_token": ["payload"],
    "shadow_context": ["payload"],
    "shadow_probe": ["payload", "shadow_context", "shadow_index"],
    "shadow_pair": ["json_member", "payload", "shadow_context", "shadow_probe"],
    "shadow_functions": ["template_requirements", "template_scope"],
    "shadow_arguments": ["comparison_policy", "shadow_functions"],
    "server_write": ["server_map"],
    "server_lookup": ["exchange", "providers"],
    "server_reply": ["exchange", "server_descriptor", "server_write"],
    "client_area": ["providers"],
    "client_wait": ["client_loading"],
    "client_activation": ["client_area", "providers", "resource_catalog", "client_loading"],
    "interpolation_slot": ["expression_limits", "expression_tree", "interpolation_literal"],
    "interpolation_policy": ["interpolation_literal", "interpolation_slot"],
    "interpolation_source": ["interpolation_literal", "interpolation_policy"],
    "interpolation_value": ["logical_values", "format_literals", "format_render"],
    "expression_decimal": ["manifest_policy"],
    "template_files": ["template_size", "template_budget"],
    "template_location": ["manifest_errors"],
    "template_directive": ["lex_characters"],
    "json_leaf": ["logical_values", "json_escaping"],
    "json_fragments": ["json_layout"],
    "json_encoding": ["json_escaping", "json_fragments"],
    "json_walk": ["json_leaf", "json_fragments"],
    "index_binding": ["index_demand", "logical_values"],
    "index_chain": ["index_binding", "logical_values"],
    "comparison_coercion": ["logical_values"],
    "comparison_identity": ["logical_values"],
    "comparison_number": ["logical_values", "lex_number"],
    "comparison_operator": ["comparison_identity", "logical_values", "lex_nodes"],
    "comparison_result": ["logical_values", "comparison_coercion", "comparison_number", "comparison_operator", "comparison_identity"],
    "array_contains": ["logical_values", "comparison_result"],
    "collection_path": ["filter_path"],
    "json_reader": ["json_units"],
    "json_object": ["action_inputs", "json_binding", "step_dictionary"],
    "json_lookup": ["action_inputs", "json_object", "step_dictionary"],
    "template_motion": ["template_reader"],
    "template_expansion": ["template_motion", "template_reader"],
    "template_result": ["template_reader"],
    "template_basic": ["template_cursor", "template_reader", "template_motion"],
    "template_items": ["template_motion", "template_basic", "template_expansion"],
    "template_splice": ["template_cursor", "template_reader", "template_expansion"],
    "template_return": ["template_motion", "template_cursor", "template_expansion"],
    "template_size": ["payload", "job_tokens", "template_budget"],
    "template_projection": ["template_basic", "template_items"],
    "lex_identifier": ["expression_calls", "lex_words", "lex_order", "lex_projection"],
    "lex_primary": ["lex_identifier", "lex_order"],
    "lex_characters": ["lex_scan", "lex_number"],
    "lex_projection": ["lex_characters", "lex_lookahead", "lex_number"],
    "lex_precedence": ["lex_order", "lex_finish", "lex_operator"],
    "lex_reduce": ["lex_order", "lex_precedence"],
    "lex_arguments": ["lex_order", "expression_limits"],
    "lex_children": ["expression_tree"],
    "lex_nodes": ["lex_order", "lex_operator"],
    "lex_flush": ["lex_order", "lex_precedence", "lex_arguments"],
    "lex_nesting": ["lex_order"],
    "lex_scan": ["lex_nesting", "lex_order"],
    "lex_operator": ["lex_order", "lex_scan"],
    "lex_quote": ["lex_order"],
    "lex_words": ["expression_calls", "lex_order"],
    "lex_finish": ["lex_order", "lex_words", "lex_nesting"],
    "lex_lookahead": ["lex_order", "lex_words"],
    "lex_admission": ["lex_order", "lex_number", "lex_decimal", "lex_quote", "lex_finish", "lex_operator", "lex_words"],
    "issue_replay": ["completion"],
    "issue_logging": ["completion"],
    "issue_prefix": ["live_queue"],
    "issue_publication": ["completion", "issue_replay", "issue_history"],
    "issue_policy": ["preparation_owner", "completion"],
    "issue_capacity": ["completion", "issue_replay", "issue_policy"],
    "preparation_catches": ["action_failures", "preparation_issues"],
    "preparation_owner": ["completion", "issue_metadata"],
    "infrastructure_fields": ["completion", "fields", "timeline_fields"],
    "preparation_policy": ["preparation_issues", "issue_history", "preparation_owner"],
    "setup_details": ["context_setup"],
    "setup_groups": ["expression_dictionary"],
    "workflow_display": ["setup_groups"],
    "disk_warning": ["checkout_inputs", "enum_values", "update_trace"],
    "workflow_admission": ["expression_dictionary", "setup_groups"],
    "context_search": ["context_candidate"],
    "marker_limits": ["marker_property"],
    "marker_property": ["commands"],
    "marker_result": ["composite_execution", "encoding", "step_results"],
    "marker_wire": ["checkout_inputs", "step_scope", "step_results", "encoding", "marker_property", "marker_result"],
    "docker_bindings": ["resolution_policy"],
    "docker_port_policy": ["docker_bindings", "resolution_policy"],
    "input_fields": ["input_notices", "manifest_metadata", "template_fields"],
    "input_scope": ["template_nodes", "template_requirements", "expression_limits"],
    "input_warning_policy": ["input_notices", "input_warnings"],
    "output_keys": ["composite_outputs", "template_fields", "template_nodes"],
    "metadata_scope": ["template_nodes", "template_requirements"],
    "docker_entries": ["action_inputs", "composite_environment", "docker_environment", "step_dictionary"],
    "manifest_metadata": ["input_notices", "template_candidates", "template_mapping", "template_nodes", "template_requirements", "template_validation"],
    "input_warnings": ["input_notices"],
    "docker_environment": ["action_inputs", "composite_environment", "step_dictionary", "template_mapping", "template_nodes", "template_scope"],
    "composite_keys": ["template_fields", "template_nodes", "template_properties"],
    "composite_shape": ["composite_keys", "template_nodes", "template_fields", "template_properties"],
    "composite_reader": ["composite_shape", "template_candidates", "template_closure", "template_fields", "template_mapping", "template_nodes", "template_scope"],
    "manifest_lifecycle": ["action_runtime", "embedded_load", "composite_post"],
    "script_projection": ["snapshot_condition", "job_conditions"],
    "manifest_equality": ["comparison_policy"],
    "manifest_keys": ["input_notices", "template_fields"],
    "manifest_access": ["manifest_keys"],
    "manifest_membership": ["template_properties", "template_nodes"],
    "manifest_schema": ["template_candidates", "template_closure", "template_mapping", "template_nodes", "manifest_keys"],
    "manifest_failure": ["action_runtime"],
    "manifest_errors": ["manifest_failure"],
    "server_activation": ["broker_rotation"],
    "server_forward": ["exchange", "locations", "runner_channels", "vss_client"],
    "event_replay": ["enterprise_gate", "webhook_payload"],
    "hook_schedule": ["job_admission", "snapshot_result", "shutdown_steps"],
    "event_encoding": ["enterprise_gate", "context_access", "webhook_payload"],
    "job_environment": ["context_access", "step_dictionary"],
    "context_access": ["enterprise_gate", "step_scope", "webhook_payload"],
    "artifact_path": ["plugin_values", "artifacts"],
    "job_setup": ["container_setup"],
    "job_admission": ["job_setup", "publication"],
    "webhook_payload": ["enterprise_gate"],
    "action_history": ["composite_scope"],
    "action_identity": ["webhook_payload", "capabilities"],
    "environment_buffer": ["step_dictionary"],
    "environment_command": ["commands", "command_files"],
    "queue_start": ["reporting", "queue_shutdown"],
    "queue_admission": ["log_dispatch", "console_policy"],
    "timeline_detail": ["record_modes", "reporting"],
    "command_routing": ["commands", "telemetry_exposure"],
    "command_feedback": ["commands", "command_debug"],
    "issue_projection": ["issue_metadata", "subject_mounts"],
    "job_step_paths": ["input_paths", "subject_mounts", "job_mounts"],
    "job_volume": ["action_mounts", "container_fields"],
    "job_alias": ["action_mounts", "subject_mounts", "container_fields"],
    "results_history": ["results_delivery", "flow"],
    "results_delivery": ["publication", "reporting", "routes", "flow", "direct_reader"],
    "results_batch": ["publication"],
    "results_groups": ["reporting"],
    "results_envelope": ["reporting", "results_bridge", "routes", "uploads"],
    "results_bridge": ["log_dispatch", "reporting", "routes", "uploads"],
    "github_setup": ["enterprise_gate", "enterprise_urls", "github_seed", "step_dictionary"],
    "enterprise_urls": ["enterprise_gate", "checkout_remote", "step_dictionary", "github_seed"],
    "enterprise_gate": ["hosting"],
    "github_seed": ["capabilities", "step_dictionary"],
    "dap_shutdown": ["dap_control"],
    "dap_pause": ["dap_control"],
    "dap_control": ["diagnostics", "dap_exchange"],
    "dap_disconnect": ["diagnostics", "completion", "encoding", "telemetry_inputs"],
    "dap_startup": ["publication", "telemetry_inputs", "encoding"],
    "dap_tunnel": ["diagnostics"],
    "dap_session": ["dap_reply"],
    "dap_reply": ["dap_route", "dap_headers", "dap_upgrade", "diagnostics"],
    "dap_upgrade": ["dap_headers", "diagnostics"],
    "dap_headers": ["dap_frames"],
    "dap_route": ["dap_preface"],
    "direct_request": ["routes", "headers", "encoding", "direct_auth"],
    "direct_auth": ["headers", "routes", "archives", "job_access"],
    "probe_link": ["broker_probe", "diagnostics"],
    "sdk_connect": ["exchange"],
    "sdk_invoker": ["identity", "headers"],
    "sdk_buffer": ["locations", "sdk_forward"],
    "sdk_raw_send": ["routes", "raw_reader"],
    "sdk_forward": ["locations", "vss_reader"],
    "sdk_verbs": ["locations"],
    "hook_members": ["hook_execution", "hook_context"],
    "job_projection": ["step_dictionary", "service_object", "hook_context"],
    "service_object": ["hook_context", "step_dictionary", "container_context"],
    "job_status": ["encoding", "completion", "step_results", "job_outcomes"],
    "job_dictionary": ["step_dictionary"],
    "template_paths": ["input_paths", "workspace_paths", "expression_files"],
    "feed_policy": ["feed_url", "reporting", "feed_delivery"],
    "feed_close": ["feed_delivery", "reporting"],
    "feed_delivery": ["console", "reporting"],
    "feed_open": ["routes", "headers", "identity", "feed_url", "reporting"],
    "raw_consumers": ["raw_entity", "flow", "polling"],
    "raw_entity": ["flow", "sdk_content"],
    "setup_storage": ["work_access", "publication", "scratch_lifecycle", "job_telemetry"],
    "work_access": ["publication"],
    "tool_context": ["tool_search", "job_mounts", "subject_mounts"],
    "lease_effects": ["lease_advance", "lease_policy", "renewal_policy", "renewal_channel", "renew_name", "leases", "transport"],
    "lease_history": ["lease_advance", "lease_policy"],
    "lease_advance": ["lease_fault", "lease_policy", "lease_reader", "leases", "flow"],
    "lease_fault": ["dispatch_join", "dispatch_watchdog", "lease_join", "renewal_reply", "leases"],
    "lease_reader": ["flow", "renewal_reply", "refresh_policy", "lease_policy", "completion_envelope", "completion_types", "leases"],
    "lease_join": ["dispatch_watchdog", "dispatch_join", "dispatch_start", "completion", "recovery_gate"],
    "lease_policy": ["leases", "renewal_reply", "renewal_channel", "runner_connect", "transport", "vss_client"],
    "broker_rotation": ["sessions"],
    "listener_refresh": ["controller", "handshake", "polling", "sessions", "runner_connect", "vss_client", "registration", "transport"],
    "renewal_channel": ["leases", "runner_channels", "runner_connect", "vss_client", "transport"],
    "renewal_reply": ["flow", "leases", "renew_name", "renewal_policy", "sdk_content", "vss_failure", "vss_client"],
    "completion_envelope": ["completion_types", "sdk_content", "vss_failure", "vss_client", "flow", "exception_unwrap", "jobs"],
    "runner_channels": ["locations", "vss_client"],
    "runner_connect": ["exchange", "vss_client", "transport"],
    "completion_control": ["completion_types", "jobs", "queue_retry"],
    "completion_types": ["exception_keys", "jobs"],
    "script_format": ["step_messages", "script_templates"],
    "script_search": ["script_policy", "which_lookup"],
    "script_policy": ["run_defaults"],
    "which_lookup": ["which_path"],
    "which_path": ["path_history", "path_prefix"],
    "queue_retry": ["flow", "jobs"],
    "queue_completion": ["queue_shutdown", "completion", "job_telemetry"],
    "queue_shutdown": ["timeline_pass", "timeline_trace"],
    "recovery_spool": ["locations", "recovery_channel", "recovery_record", "recovery_upload"],
    "recovery_record": ["recovery_channel", "recovery_files", "locations"],
    "recovery_policy": ["bindings", "completion", "dispatch_watchdog", "recovery_gate"],
    "recovery_channel": ["locations", "vss_client", "vss_shape", "vss_path", "query_fields", "recovery_upload"],
    "update_mock": ["update_archive", "updates"],
    "update_events": ["update_trace", "update_stages"],
    "update_archive": ["updates"],
    "update_advice": ["update_versions", "updates"],
    "update_catalog": ["updates", "locations", "vss_client", "vss_path", "query_fields"],
    "update_sender": ["locations", "query_fields", "vss_client", "update_notice", "update_stages"],
    "update_notice": ["update_stages", "updates"],
    "update_stages": ["sessions"],
    "update_attempt": ["updates"],
    "update_versions": ["update_segments", "updates"],
    "recovery_files": ["completion"],
    "recovery_gate": ["bindings", "completion"],
    "tracking_policy": ["orphan_environ", "process_policy"],
    "orphan_observer": ["orphan_environ", "orphan_ps", "orphan_snapshot"],
    "orphan_ps": ["orphan_snapshot"],
    "orphan_environ": ["orphan_snapshot"],
    "orphan_snapshot": ["process_policy"],
    "checkout_matcher": ["matcher_commands", "matcher_output"],
    "checkout_progress": ["checkout_state"],
    "checkout_prepare": ["checkout_local", "checkout_remote"],
    "checkout_local": ["checkout_cli"],
    "checkout_state": ["checkout", "checkout_headers", "input_environment", "plugin_wire"],
    "checkout_headers": ["capabilities", "checkout", "plugin_wire"],
    "checkout_invoker": ["checkout"],
    "checkout_cli": ["checkout"],
    "checkout_refs": ["checkout", "checkout_pull"],
    "checkout_remote": ["checkout"],
    "checkout_inputs": ["checkout", "checkout_hash"],
    "checkout_hash": ["json_units"],
    "plugin_debug": ["plugin_wire", "plugin_values"],
    "plugin_wire": ["commands"],
    "signal_policy": ["process_signals", "dispatch_cancel"],
    "plugin_service": ["identity", "proxy_route"],
    "plugin_context": ["capabilities", "commands", "process_input", "process_callers"],
    "plugin_host": ["plugin_catalog"],
    "plugin_catalog": ["capabilities", "step_handlers", "action_runtime"],
    "process_steps": ["process_callers", "process_readers", "process_exit", "continue_policy"],
    "registration_write_policy": ["agent_requests", "registration_forms", "registration_lookup"],
    "registration_pool_policy": ["registration", "registration_defaults", "registration_groups"],
    "process_callers": ["process_signals", "process_start", "process_input"],
    "process_exit": ["process_readers", "stream_delivery"],
    "registration_save": ["step_messages", "registration_reply"],
    "registration_reply": ["registration", "job_access"],
    "registration_attempt": ["registration", "agent_requests", "prompt_values"],
    "registration_lookup": ["agent_requests", "agent_body", "routes", "registration_forms"],
    "registration_groups": ["registration"],
    "registration_defaults": ["registration_arguments", "prompt_values"],
    "registration_arguments": ["startup", "prompt_values"],
    "argument_history": ["command_tokens"],
    "command_tokens": ["startup"],
    "proxy_diagnostics": ["proxy_credentials", "headers", "diagnostics"],
    "proxy_credentials": ["split_pair"],
    "proxy_route": ["proxy_match"],
    "proxy_match": ["route_keys", "proxy_entries"],
    "proxy_entries": ["split_pair", "proxy_octets"],
    "proxy_settings": ["job_proxy", "identity"],
    "uses_split": ["uses_repository", "uses_policy"],
    "uses_policy": ["uses_repository", "uses_reference", "actions", "embedded_load"],
    "uses_reference": ["uses_repository", "container_template", "embedded_load", "actions"],
    "path_policy": ["path_history", "path_prefix"],
    "embedded_load": ["action_runtime", "composite_post", "actions"],
    "action_build": ["action_setup", "action_image", "registry_pull", "capabilities"],
    "image_groups": ["actions"],
    "action_setup": ["action_files", "action_image", "step_handlers", "capabilities", "workspace_paths"],
    "action_image": ["action_files", "workspace_paths"],
    "path_prefix": ["path_history"],
    "path_history": ["commands", "command_files"],
    "action_files": ["actions"],
    "renewal_policy": ["renew_name"],
    "shutdown_steps": ["encoding", "handoff", "snapshot_result", "composite_cancellation", "shutdown_delivery", "completion"],
    "shutdown_delivery": ["dispatch_watchdog", "handoff", "listener_signals"],
    "listener_signals": ["handoff"],
    "migration_probe": ["registration", "oauth", "migration_claims"],
    "migration_claims": ["registration"],
    "docker_probe": ["docker_cgroup", "docker_version"],
    "docker_version": ["container_setup"],
    "docker_cgroup": ["container_setup", "step_messages"],
    "command_entries": ["command_properties"],
    "command_properties": ["split_pair"],
    "matcher_events": ["matcher_registry", "matcher_output"],
    "matcher_registry": ["matcher_commands"],
    "workspace_policy": ["workspace_cleanup"],
    "migration_sender": ["locations", "oauth", "query_fields", "vss_client"],
    "matcher_commands": ["matcher_output"],
    "docker_option": ["job_proxy"],
    "renew_name": ["leases"],
    "job_proxy": ["container_fields"],
    "job_mounts": ["container_fields", "subject_mounts"],
    "registry_pull": ["capabilities"],
    "registry_image": ["capabilities"],
    "container_projection": ["container_template"],
    "throttle_warning": ["completion", "redaction", "throttle_headers"],
    "throttle_headers": ["transport"],
    "dispatch_watchdog": ["completion", "dispatch_start", "handoff"],
    "dispatch_start": ["handoff", "jobs"],
    "dispatch_join": ["dispatch_registry", "leases"],
    "dispatch_cancel": ["dispatch_registry", "leases", "sessions"],
    "service_policy": ["docker_ports", "service_health"],
    "dispatch_registry": ["leases", "lifecycle"],
    "continue_policy": ["completion", "job_outcomes", "encoding"],
    "container_cleanup": ["container_engine"],
    "container_context": ["docker_ports", "step_dictionary"],
    "expression_dictionary": ["expression_order", "job_tokens", "logical_values", "payload"],
    "container_setup": ["job_conditions", "step_messages"],
    "checkout_move": ["uri_edges", "route_keys"],
    "workspace_resolution": ["workspace_paths", "workspace_command"],
    "workspace_command": ["commands", "uri_edges", "workspace_tracking"],
    "workspace_tracking": ["workspace_cleanup", "workspace_paths"],
    "composite_cancellation": ["action_runtime", "job_conditions"],
    "input_paths": ["subject_mounts"],
    "composite_post": ["action_runtime"],
    "composite_environment": ["step_dictionary"],
    "input_policy": ["action_inputs", "action_runtime"],
    "composite_outputs": ["composite_execution", "step_scope", "step_dictionary"],
    "composite_execution": ["completion"],
    "composite_scope": ["action_runtime", "step_scope"],
    "step_publication": ["step_dictionary", "step_results", "step_scope"],
    "input_environment": ["action_inputs", "step_dictionary"],
    "action_inputs": ["step_dictionary"],
    "step_scope": ["command_files", "step_references"],
    "step_results": ["encoding", "job_outcomes"],
    "action_exports": ["action_mounts", "action_delivery", "container_fields", "command_files", "subject_mounts"],
    "dap_names": ["archives", "dap_stack", "dap_source", "diagnostic_metadata", "encoding"],
    "dap_stack": ["dap_fields"],
    "dap_predict": ["action_runtime"],
    "dap_layout": ["action_runtime", "dap_quote"],
    "action_delivery": ["container_fields", "command_files"],
    "dap_quote": ["dap_source"],
    "action_mounts": ["subject_mounts"],
    "dap_source": ["dap_fields"],
    "dap_evaluate": ["dap_inspect"],
    "dap_inspect": ["dap_scopes", "dap_exchange"],
    "dap_values": ["dap_fields", "dap_paths"],
    "diagnostic_run": ["diagnostic_bundle", "diagnostic_metadata", "child_environment"],
    "diagnostic_bundle": ["diagnostic_files", "diagnostic_queue"],
    "diagnostic_queue": ["log_dispatch", "locations", "routes", "uploads"],
    "diagnostic_metadata": ["encoding", "fields", "queue_fields", "job_outcomes", "diagnostic_names"],
    "snapshot_result": ["encoding", "completion", "snapshot_preflight"],
    "snapshot_request": ["fields", "nested_fields"],
    "snapshot_preflight": ["child_environment", "snapshot_compare"],
    "snapshot_compare": ["comparison_policy", "snapshot_version", "template_nodes", "template_methods", "template_properties"],
    "snapshot_condition": ["job_conditions", "template_nodes", "template_requirements", "template_scope"],
    "snapshot_version": ["subject_scan", "installation_input"],
    "subject_list": ["subject_files", "subject_history", "subject_order"],
    "subject_paths": ["subject_scan", "subject_mounts", "subject_lines", "subject_history", "query_codec"],
    "subject_mounts": ["container_fields"],
    "subject_lines": ["subject_scan", "subject_scheme", "subject_digest"],
    "subject_digest": ["subject_scan"],
    "subject_scheme": ["subject_scan", "route_keys"],
    "subject_files": ["command_files", "encoding", "capabilities", "child_environment"],
    "template_closure": ["template_fields", "template_mapping", "template_nodes", "template_candidates", "template_properties", "job_tokens"],
    "template_mapping": ["job_tokens", "template_nodes", "template_candidates", "template_properties", "template_scope"],
    "format_render": ["expression_format", "format_policy", "format_scan", "format_literals"],
    "format_literals": ["expression_format", "format_policy", "format_scan"],
    "format_scan": ["format_policy"],
    "format_policy": ["expression_format"],
    "template_candidates": ["template_nodes", "template_properties"],
    "template_properties": ["template_fields", "template_nodes"],
    "template_scope": ["template_nodes", "template_requirements"],
    "template_requirements": ["template_nodes"],
    "template_fields": ["template_nodes"],
    "template_methods": ["comparison_policy", "encoding", "template_nodes"],
    "expression_files": ["record_fields"],
    "expression_tree": ["expression_limits"],
    "expression_limits": ["expression_calls"],
    "expression_calls": ["job_conditions"],
    "crash_patch": ["completion", "locations", "record_modes", "enum_values"],
    "crash_capture": ["completion", "issue_metadata", "step_messages"],
    "timeline_trace": ["reporting", "timeline_pass"],
    "timeline_pass": ["reporting", "publication"],
    "record_replay": ["record_modes", "reporting"],
    "record_modes": ["fields", "timeline_fields"],
    "output_map": ["job_telemetry", "fields", "route_keys", "job_outcomes", "timeline_fields", "wire_names"],
    "archive_layout": ["action_failures", "action_records", "encoding", "telemetry_inputs"],
    "agent_maps": ["agent_requests", "fields", "sdk_converters", "property_values", "property_items", "agent_body", "wire_names", "discovery_fields"],
    "wire_names": ["fields", "timeline_fields", "property_items", "serializer_state", "encoding", "route_keys"],
    "agent_body": ["agent_requests", "fields", "queue_fields"],
    "agent_requests": ["registration", "locations"],
    "step_policy": ["completion", "step_messages", "live_queue"],
    "telemetry_exposure": ["commands", "encoding", "job_telemetry", "telemetry_inputs", "telemetry_policy"],
    "action_records": ["encoding", "job_telemetry", "telemetry_inputs", "telemetry_policy", "resolution_events", "action_failures"],
    "action_failures": ["actions", "archives", "resolution_events"],
    "resolution_policy": ["actions", "child_environment", "resolution_events"],
    "step_projection": ["action_runtime", "completion", "fields", "job_telemetry", "step_origin", "step_telemetry"],
    "step_handlers": ["action_runtime", "step_origin"],
    "step_origin": ["action_runtime"],
    "step_telemetry": ["completion", "encoding", "fields", "job_telemetry", "step_messages", "timeline_fields"],
    "step_messages": ["completion"],
    "telemetry_policy": ["assignment", "command_history", "encoding", "fields", "job_telemetry", "timeline_fields"],
    "command_history": ["commands", "telemetry_inputs"],
    "resolution_events": ["actions", "encoding", "telemetry_inputs"],
    "manifest_policy": ["yaml_numbers", "yaml_values"],
    "comparison_policy": ["child_environment", "comparison_errors", "encoding"],
    "probe_telemetry": ["worker_probes", "queue_fields", "fields", "encoding"],
    "telemetry_inputs": ["commands", "encoding", "reporting"],
    "hook_policy": ["hook_execution", "hook_context"],
    "job_telemetry": ["completion", "encoding", "enum_values", "fields", "jobs", "timeline_fields"],
    "hook_context": ["hook_execution"],
    "hook_execution": ["sdk_scalars"],
    "console_policy": ["console", "live_queue", "reporting"],
    "manifest_scalars": ["yaml_values"],
    "yaml_values": ["yaml_numbers"],
    "type_tags": ["enum_values", "payload"],
    "json_units": ["service_error"],
    "container_fields": ["command_files"],
    "tar_boundary": ["archives"],
    "record_fields": ["handoff", "updates"],
    "live_queue": ["reporting", "console"],
    "background_messages": ["background_plan", "background_history", "background_policy", "encoding"],
    "stream_delivery": ["matcher_state"],
    "background_history": ["background_plan", "background_policy", "background_run"],
    "background_policy": ["background_plan", "background_run", "completion", "process_policy"],
    "background_wire": ["background_plan", "fields", "timeline_fields"],
    "background_run": ["background_plan", "completion", "route_keys"],
    "installation_input": ["settings", "transport_input"],
    "background_plan": ["route_keys"],
    "process_policy": ["encoding", "job_outcomes"],
    "transport_input": ["headers", "routes"],
    "variable_secrets": ["handoff", "mask_encoders"],
    "http_policy": ["flow", "transport", "poll_failures", "broker_creation", "broker_trial"],
    "direct_reader": ["routes", "flow", "actions", "uploads", "poll_failures"],
    "service_error": ["vss_failure", "transport"],
    "refresh_policy": ["sdk_content", "vss_reader", "flow"],
    "raw_reader": ["routes", "flow", "jobs", "poll_failures", "broker_creation", "sessions", "controller", "sdk_content"],
    "vss_failure": ["vss_client", "exception_unwrap", "transport", "flow", "exception_policy", "sdk_content"],
    "vss_reader": ["locations", "vss_shape", "encoding", "flow", "sdk_content", "updates"],
    "sdk_content": ["flow", "transport"],
    "exception_unwrap": ["vss_client", "exception_keys", "exception_names"],
    "exception_policy": ["polling", "poll_failures"],
    "exception_keys": ["vss_client"],
    "session_request": ["handshake", "lifecycle", "assignment"],
    "vss_request": ["locations", "vss_client", "vss_shape", "query_fields", "vss_path", "resource_catalog", "api_version", "file_download", "transport"],
    "vss_path": ["locations", "vss_shape", "route_template"],
    "route_template": ["route_keys", "uri_edges"],
    "connection_request": ["exchange", "query_codec", "uri_edges"],
    "upload_attempts": ["artifacts"],
    "file_upload": ["artifacts"],
    "file_download": ["artifacts"],
    "query_fields": ["locations", "vss_client", "vss_shape", "query_codec", "uri_edges"],
    "query_codec": ["uri_edges"],
    "broker_creation": ["broker_trial", "flow", "poll_failures", "sessions"],
    "access_mappings": ["providers", "uri_edges"],
    "resource_catalog": ["api_version", "locations", "transport"],
    "definition_cache": ["exchange", "locations", "providers"],
    "providers": ["transport"],
    "api_version": ["exchange", "locations"],
    "broker_trial": ["lifecycle", "sessions", "settings"],
    "log_dispatch": ["locations", "log_pages", "reporting", "uploads"],
    "request_priority": ["sdk_network", "sdk_retries", "transport"],
    "broker_probe": ["diagnostics"],
    "worker_probes": ["diagnostics", "headers", "routes"],
    "sdk_retries": ["headers", "sdk_network", "transport"],
    "sdk_network": ["oauth"],
    "sdk_scalars": ["enum_values"],
    "property_items": ["discovery_fields", "fields", "property_values", "queue_fields"],
    "artifact_types": ["artifacts", "fields", "timeline_fields"],
    "sdk_converters": ["incoming"],
    "serializer_state": ["fields", "incoming", "nested_fields", "payload", "queue_fields", "timeline_fields"],
    "registration_forms": ["enum_values", "fields", "queue_fields", "registration"],
    "matcher_output": ["completion"],
    "poll_failures": ["controller", "oauth", "polling", "sessions", "transport"],
    "mask_policy": ["mask_setup"],
    "mask_encoders": ["redaction"],
    "mask_setup": ["enum_values", "handoff", "incoming"],
    "settings": ["lifecycle", "oauth", "registration", "sessions"],
    "startup": ["archives", "lifecycle"],
    "issue_metadata": ["completion"],
    "child_environment": ["bindings", "capabilities", "job_access"],
    "dap_exchange": ["dap_fields", "diagnostics"],
    "dap_frames": ["diagnostics"],
    "redaction": ["completion", "reporting"],
    "command_files": ["encoding", "job_outcomes"],
    "polling": ["sessions", "controller"],
    "job_outcomes": ["completion", "encoding"],
    "job_tokens": ["payload"],
    "nested_fields": ["fields"],
    "hosting": ["capabilities", "job_access"],
    "assignment": ["bindings", "flow", "handshake", "jobs", "leases", "sessions"],
    "bindings": ["flow"],
    "console": ["reporting"],
    "controller": ["encoding", "handshake", "lifecycle", "sessions"],
    "discovery_fields": ["fields"],
    "encoding": ["completion", "publication", "reporting", "routes"],
    "flow": ["jobs", "leases"],
    "handshake": ["sessions"],
    "headers": ["archives", "routes"],
    "incoming": ["fields", "payload"],
    "job_access": ["archives", "capabilities", "oauth", "payload"],
    "lifecycle": ["assignment", "completion", "encoding", "sessions"],
    "publication": ["completion", "reporting"],
    "queue_fields": ["fields"],
    "queue_patch": ["completion", "encoding", "fields", "leases", "locations", "queue_fields"],
    "timeline_fields": ["fields"],
    "uploads": ["reporting", "routes"],
    "vss_client": ["leases", "locations", "vss_shape"],
    "vss_shape": ["locations"],
}
TABLES = {"boundaries.tsv", "callbacks.tsv", "context_calls.tsv", "deliveries.tsv", "exception_keys/classes.tsv",
          "exception_keys/mappings.tsv",
          "locations/locations.tsv", "members.tsv", "member_scope.tsv", "mutations.tsv", "production.tsv",
          "routes/routes.tsv", "server_calls.tsv", "step_telemetry.tsv", "telemetry.tsv"}


@dataclass(frozen=True)
class Definition:
    signature: str
    clauses: tuple[str, ...]
    start: int
    end: int


@dataclass(frozen=True)
class Mutation:
    library: str
    function: str
    before: str
    after: str

    def apply(self, source: str, definition: Definition) -> str:
        body = source[definition.start:definition.end]
        require(self.before and self.before != self.after and body.count(self.before) == 1,
                f"{self.library}.{self.function}: stale or ambiguous mutation {self.before!r}")
        return source[:definition.start] + body.replace(self.before, self.after) + source[definition.end:]


def cases(root: Path, definitions: dict[str, dict[str, Definition]]) -> list[Mutation]:
    tests = []
    for line in (root / "mutations.tsv").read_text().splitlines():
        parts = line.split("\t")
        require(len(parts) == 4, f"invalid negative control {line!r}")
        case = Mutation(*parts)
        require(case.library in definitions and case.function in definitions[case.library],
                f"unknown mutation target {case.library}.{case.function}")
        case.apply((root / case.library / "src/lib.rt").read_text(), definitions[case.library][case.function])
        tests.append(case)
    exercised = {(case.library, case.function) for case in tests}
    missing = sorted(f"{library}.{name}"
                     for library, functions in definitions.items()
                     for name in functions if (library, name) not in exercised)
    require(not missing, f"missing negative controls for {', '.join(missing)}")
    require({c.library for c in tests} == set(definitions) and len(set(tests)) == len(tests),
            "each protocol library needs at least one unique negative control")
    return tests


def check_build(path: Path, name: str) -> None:
    """Admit exactly one proof-bearing library with no native/axiomatic imports."""
    rule = ast.parse(path.read_text(), filename=str(path)).body
    require(len(rule) == 2 and all(isinstance(x, ast.Expr) and isinstance(x.value, ast.Call)
                                   and isinstance(x.value.func, ast.Name) for x in rule),
            f"{path}: expected one load and one Rattle library")
    load, target = [x.value for x in rule]
    require(load.func.id == "load" and not load.keywords and
            [ast.literal_eval(arg) for arg in load.args] == ["@rattle//bazel:rules.bzl", "rattle_library"],
            f"{path}: unreviewed Bazel rules")
    require(target.func.id == "rattle_library" and not target.args and len(target.keywords) == 3,
            f"{path}: expected one proved library")
    settings = {arg.arg: ast.literal_eval(arg.value) for arg in target.keywords}
    dependencies = ["@rattle//library/std", *PRODUCTION_DEPS.get(name, [])]
    dependencies.extend(f"//github_protocol/{dep}" for dep in MODEL_DEPS.get(name, []))
    require(settings.get("proved") is True and settings.get("name") == name
            and settings.get("deps") == dependencies, f"{path}: unexpected proof settings")


def program_text(text: str) -> str:
    """Hide comments and quoted text, preserving character offsets for edits."""
    # A URL or escaped quote cannot start a comment. The protocol subset
    # uses ordinary single-line strings and line comments.
    program = re.sub(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*', lambda m: " " * len(m[0]), text)
    require('"' not in program, "unsupported string literal in protocol source")
    return program


def functions(path: Path) -> dict[str, Definition]:
    """Require the small, deliberately restricted layout used by these libraries."""
    text = path.read_text()
    program = program_text(text)
    require(not re.search(r"\b(?:requires|unsafe|unconfined|unproved|extern|axiom|mod|asm|partial)\b|/\*",
                          program), f"{path}: unexpected assumption or source form")
    attributes = [text[m.start():m.end()] for m in re.finditer(r"#!?\[[^\]]*\]", program)]
    require(all(attr in {'#![targets("x86_64-linux")]', "#![total]", "#[total]",
                         "#[derive(Clone, Copy)]", "#[derive(Drop)]"} for attr in attributes),
            f"{path}: unreviewed attribute")
    total = "#![total]" in attributes
    pattern = re.compile(r"^(?:#\[total\]\s+)?pub fn (\w+)\((.*?)^\{(.*?)^\}", re.M | re.S)
    definitions = {}
    for match in pattern.finditer(program):
        name = match[1]
        require(total or match[0].startswith("#[total]"), f"{path}: {name} is not total")
        require(name not in definitions, f"{path}: duplicate definition {name}")
        blocks = list(re.finditer(r"\bensures(?:\s+(\w+))?\s*\{", match[2]))
        clauses = tuple(block[1] for block in blocks)
        # Rattle reserves "value" for FIRST_ENSURES. Its diagnostic is
        # an unnamed "returns", which cannot identify the intended clause.
        require(clauses and all(clauses) and "value" not in clauses and len(set(clauses)) == len(clauses)
                and re.search(r"\bresult\b", match[2]),
                f"{path}: missing or ambiguous named postcondition for {name}")
        # A lemma comparing two specifications belongs in proofs/. A named
        # return clause must also observe this call. Mutable slices can
        # expose a new value independently of the ordinary return.
        mutable = set(re.findall(r"\b(\w+)\s*:\s*&\s*mut\b", match[2][:blocks[0].start()]))
        for i, block in enumerate(blocks):
            end = blocks[i + 1].start() if i + 1 < len(blocks) else len(match[2])
            term = match[2][block.end():end]
            changed = set(re.findall(r"(?<![\w.])(\w+)\.new\b", term))
            require(re.search(r"(?<![\w.])result\b", term) or changed & mutable,
                    f"{path}: {name}.{block[1]} does not reference an output")
        definitions[name] = Definition(text[match.start(2):match.end(2)], clauses, match.start(3), match.end(3))
    require(definitions and len(definitions) == len(re.findall(r"\bfn\s+", program)),
            f"{path}: account for each function and put its body braces in column one")
    return definitions


COORDINATOR = "src/Runner.Worker/BackgroundStepCoordinator.cs"


def coordinator_anchors(lines: list[str], references: dict[str, set[tuple[int, int]]], library: str) -> None:
    """Keep the end of each method in view, even after a conditional wait."""
    # These C# methods have unique names and a closing brace at declaration
    # indentation. Fail closed on an overload or different layout at a new pin.
    execution = {
        "StartBackgroundStep": ("register",),
        "ExecuteBackgroundStepCoreAsync": ("body_result", "complete"),
        "WaitForUnwaitedStepsAsync": ("aggregate", "controls"),
        "RunControlFlowAsync": ("select", "lookup", "controls"),
        "WaitForStepTasksAsync": ("lookup", "after"),
        "CancelStepsAsync": ("select", "lookup", "controls"),
        "CancelWithGracePeriodAsync": ("after", "grace"),
        "CompleteWaitedSteps": ("lookup", "stage", "aggregate", "controls"),
    }
    output = {
        "InitializeCoordinator": ("reset",),
        "DescribeSteps": ("describe", "opening"),
        "ReportCompletedSteps": ("status", "detail", "summary", "report"),
        "RunControlFlowAsync": ("opening", "summary", "report"),
    }
    signature = re.compile(r"^ +(?:private|public|protected|internal) (?:[\w<>]+ )+(\w+)\(")
    procedures = {match[1] for line in lines if (match := signature.match(line))}
    require(procedures == execution.keys() | output.keys(),
            "review coordinator method inventory")
    obligations = {"background_run": execution, "background_messages": output}[library]
    for method, rules in obligations.items():
        start = re.compile(rf"^( +)(?:private|public) (?:async )?[\w<>]+ {method}\(")
        found = [(i, m[1]) for i, line in enumerate(lines, 1) if (m := start.match(line))]
        require(len(found) == 1, f"review coordinator method {method}")
        first, indent = found[0]
        last = next((i for i in range(first + 1, len(lines) + 1) if lines[i - 1] == indent + "}"), None)
        require(last is not None, f"missing end of coordinator method {method}")
        for rule in rules:
            require((first, last) in references.get(rule, set()),
                    f"{rule} must cover all of {method} at {first}-{last}")


def anchors(path: Path, definitions: dict[str, Definition], source: dict[str, list[str]] | None) -> int:
    covered = set()
    references = set()
    coordinator = {}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        label = f"{path}:{number}"
        row = line.split("\t")
        require(len(row) == 3 and len(row[2].strip()) >= 12, f"{label}: need function, anchors and obligation")
        name, ranges, _ = row
        require(name in definitions and name not in covered, f"{label}: unexpected function {name}")
        for reference in ranges.split(","):
            item = source_range(reference, source)
            references.add(item)
            if item[0] == COORDINATOR:
                coordinator.setdefault(name, set()).add(item[1:])
        covered.add(name)
    require(covered == set(definitions), f"{path}: missing obligations {sorted(set(definitions) - covered)}")
    if source is not None and path.parent.name in ("background_run", "background_messages"):
        coordinator_anchors(source[COORDINATOR], coordinator, path.parent.name)
    return len(references)


def proof_equations(path: Path, name: str, body: str) -> str:
    """Read all equations of one helper, including indented and record continuations."""
    equations = []
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith("--"):
            continue
        head = re.match(r"\w[\w-]*", line)
        if head and head[0] != name:
            break
        equations.append(line)
    require(equations and re.match(re.escape(name) + r"(?![\w-])", equations[0]),
            f"{path}: missing proof helper equations for {name}")
    return "\n" + "\n".join(equations)


def statements(directory: Path) -> list[str]:
    """Keep the meaning of supplemental theorems while allowing tactic edits."""
    result = []
    for path in sorted((directory / "proofs").glob("*.antt")):
        text = path.read_text()
        for match in re.finditer(
                r"(?m)^(?:abbrev (?:pub )?|pub )(?!from |ruleset )([\w-]+)(?: \{[^}\n]*\})?\s*:"
                r"[^\n]*(?:\n[ \t]+[^\n]+)*", text):
            statement = match[0]
            # The compiler checks generated obligations for the current
            # implementation. The names change when loops are rewritten.
            if re.search(r":\s*" + re.escape(match[1]) + r"-(?:goal|given)\b", statement):
                continue
            # Values and observers in these proofs define the inputs and
            # interpretation of claims. Include private examples too. The
            # legacy equality proofs also use abbrev, with a tactic body.
            if statement.startswith("abbrev ") and "≡" not in statement:
                statement += proof_equations(path, match[1], text[match.end():])
            result.append(f"{path.name}\n{statement}")
    return result


def contract_digest(directory: Path, definitions: dict[str, Definition]) -> str:
    """Freeze the public vocabulary and the specification, allowing new implementations and proofs."""
    program = (directory / "src/lib.rt").read_text()
    for entry in sorted(definitions.values(), key=lambda d: d.start, reverse=True):
        program = program[:entry.start] + program[entry.end:]
    # This is a change detector, not a Rattle parser. Preserve string and literal
    # text exactly, including whitespace. Drop only full-line comments.
    program = re.sub(r"(?m)^[ \t]*//.*\n", "", program)
    fields = [program, (directory / "specs/Lib.antt").read_text(), (directory / "sources.tsv").read_text(),
              *statements(directory)]
    return sha256("\0".join(fields).encode()).hexdigest()


def library(directory: Path, source: dict[str, list[str]] | None):
    check_build(directory / "BUILD.bazel", directory.name)
    required = {"src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt"}
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*")
              if p.suffix in {".rt", ".rs", ".antt"}}
    require(required <= actual <= required | {"proofs/Invariants.antt"},
            f"{directory}: unaccounted or missing module {sorted(actual ^ required)}")
    require((directory / "README.md").is_file(), f"{directory}: missing protocol notes")
    for path in directory.rglob("*.antt"):
        text = path.read_text()
        require(not re.search(r"(?m)^[ \t]*(?:pub\s+)?(?:axiom|postulate|unproved)\b", text),
                f"{path}: new assumption")
    definitions = functions(directory / "src/lib.rt")
    count = anchors(directory / "sources.tsv", definitions, source)
    return definitions, count, contract_digest(directory, definitions)


def production_calls(root: Path, definitions: dict[str, dict[str, Definition]]) -> list[tuple[str, str]]:
    """Find explicit policy calls in Rattle bodies, independently of the proof text.

    This is a refactoring guard for these sources, not a semantic call graph.
    It can detect replacing a call with a local table. The verifier and human
    review still need to check how the caller uses the result.
    """
    calls = set()
    for package, deps in PRODUCTION_DEPS.items():
        require(package in definitions, f"missing production check {package}")
        contents = (root / package / "src/lib.rt").read_text()
        names = {d.removeprefix("//") for d in deps}
        actual = set()
        for fn, rule in definitions[package].items():
            body = program_text(contents[rule.start:rule.end])
            for crate, name in re.findall(r"\b(\w+)::(\w+)\s*\(", body):
                if crate in names:
                    calls.add((f"{package}.{fn}", f"{crate}::{name}"))
                    actual.add(crate)
        require(actual == names, f"{package}: no call to {sorted(names - actual)}")
    return sorted(calls)


def production_table(calls: list[tuple[str, str]]) -> str:
    return "protocol_function\tproduction_function\n" + "".join(f"{a}\t{b}\n" for a, b in calls)


def production_coverage(module: Path, linked: set[str]) -> None:
    """Compare the qualified calls with the public API of each runner policy.

    Use the production inventory's declarative BUILD reader. Temporary
    mutation packages and the protocol libraries are never binary dependencies.
    Keep this scan independent of the minimum function list in that inventory.
    """
    sys.path.insert(0, str(ROOT.parent / "tests"))
    try:
        from proof_inventory import build_file
    finally:
        sys.path.pop(0)

    binary = build_file(module / "BUILD.bazel").get("rattle_binary", {})
    deps = binary.get("deps")
    require(binary.get("name") == "runner" and isinstance(deps, list)
            and all(isinstance(d, str) for d in deps) and len(deps) == len(set(deps))
            and "@rattle//library/std" in deps, "review the runner's policy dependencies")
    libraries = sorted(set(deps) - {"@rattle//library/std"})
    require(libraries, "no production policy libraries")
    declared = set()
    for label in libraries:
        require(re.fullmatch(r"//[a-z][a-z_0-9]*", label), f"review production policy dependency {label}")
        name = label[2:]
        directory = module / name
        source = directory / "src/lib.rt"
        require(not any(p.is_symlink() for p in (directory, source.parent, source))
                and list(directory.rglob("*.rt")) == [source],
                f"{label}: expected one production policy source at src/lib.rt")
        text = program_text(source.read_text())
        functions = re.findall(r"(?m)^pub fn (\w+)\(", text)
        require(functions and len(set(functions)) == len(functions) == len(re.findall(r"\bfn\b", text))
                and "/*" not in text and not re.search(r"\bmod\b", text),
                f"{label}: review production function declarations")
        declared.update(f"{name}::{fn}" for fn in functions)
    require(declared == linked, "review protocol coverage of production functions. "
            f"Unlinked {sorted(declared - linked)}, undeclared {sorted(linked - declared)}")


def check_production(root: Path, definitions: dict[str, dict[str, Definition]],
                     *, require_coverage: bool = False) -> int:
    calls = production_calls(root, definitions)
    require((root / "production.tsv").read_text() == production_table(calls),
            "review changed links between protocol and production functions in production.tsv")
    linked = {name for _, name in calls}
    if require_coverage:
        production_coverage(root.parent, linked)
    return len(linked)


def inventory(root: Path, source: dict[str, list[str]] | None):
    packages = sorted(path.parent for path in root.rglob("BUILD.bazel"))
    require(packages and all(path.parent == root and re.fullmatch(r"[a-z][a-z_]*", path.name)
                             for path in packages), "expected one level of named protocol packages")
    for path in root.rglob("*"):
        require(not path.is_symlink(), f"{path}: unexpected symlink in protocol model")
        if path.suffix in {".rt", ".rs", ".antt", ".bzl"} or path.name == "BUILD":
            require(path.suffix in {".rt", ".antt"} and len(path.relative_to(root).parts) == 3
                    and path.parent.parent in packages, f"unaccounted source {path}")
    locks, definitions, references = {}, {}, 0
    for directory in packages:
        rules, count, digest = library(directory, source)
        definitions[directory.name] = rules
        locks[directory.name] = digest
        references += count
    tables = {str(p.relative_to(root)) for p in root.rglob("*.tsv") if p.name != "sources.tsv"}
    require(tables == TABLES, f"unexpected or missing protocol tables: {sorted(tables ^ TABLES)}")
    locks.update({path: sha256((root / path).read_bytes()).hexdigest() for path in TABLES})
    return definitions, references, {key: f"sha256:{digest}" for key, digest in locks.items()}


def context_keys(directory: Path, source: dict[str, list[str]] | None) -> int:
    """Check the original allowlist against the closed AnTT disjunctions."""
    text = (directory / "specs/Lib.antt").read_text()
    groups = re.findall(r"(?m)^(\w+_fields) name =\n((?:[ \t]+[^\n]+\n)+)", text)
    projection = re.search(r"(?m)^export name text boolean =\n((?:[ \t]+[^\n]+\n)+)", text)
    require(projection and groups, "missing GitHub context key selection")
    expected = "(text || boolean) && (" + " || ".join(f"{name} name" for name, _ in groups) + ")"
    require(" ".join(projection[1].split()) == expected, "incomplete context projection")
    keys = []
    for name, body in groups:
        for term in body.strip().split(" ||"):
            match = re.fullmatch(r"text_eq name \[ ([0-9]+(?:, [0-9]+)*) \]", term.strip())
            require(match, f"{name}: invalid context key")
            keys.append(bytes(map(int, match[1].split(", "))).decode("ascii"))
    require("token" not in keys and len(keys) == len(set(keys)) == 39,
            "unexpected runtime GitHub token, duplicate or missing context key")
    if source is not None:
        path = "src/Runner.Worker/GitHubContext.cs"
        lines = "\n".join(source[path])
        allowlist = re.search(r"_contextEnvAllowlist = new\(StringComparer\.OrdinalIgnoreCase\)\s*"
                              r"\{([^}]+)\}", lines)
        require(allowlist and sorted(re.findall(r'"([a-z_]+)"', allowlist[1])) == sorted(keys),
                f"GitHub context selection differs from {path}")
    return len(keys)


def notes(root: Path, source: dict[str, list[str]]) -> int:
    """Check full and uniquely abbreviated file names used by package notes."""
    reference = re.compile(r"([\w./-]+\.(?:cs|js|json)):(\d+(?:[-–]\d+)?(?:,\s*\d+(?:[-–]\d+)?)*)")
    count = 0
    for readme in sorted(root.glob("*/README.md")):
        for ref in reference.finditer(readme.read_text()):
            matches = [path for path in source if path == ref[1] or path.endswith("/" + ref[1])]
            require(len(matches) == 1, f"{readme}: missing or ambiguous reference {ref[0]}")
            for span in ref[2].split(","):
                first, _, last = span.strip().replace("–", "-").partition("-")
                source_range(f"{matches[0]}:{first}-{last or first}", source)
                count += 1
    return count


def reviewed(root: Path, locks: dict[str, str]) -> None:
    expected = json.loads((root / "contracts.json").read_text())
    changed = [key for key in sorted(set(expected) | set(locks)) if expected.get(key) != locks.get(key)]
    require(not changed, f"review changed or missing protocol contracts: {', '.join(changed)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--upstream-root", type=Path, help="require this original source tree, including src/")
    mode.add_argument("--metadata-only", action="store_true", help="explicitly skip upstream source verification")
    parser.add_argument("--print-lock", action="store_true", help="print candidate contract hashes for review")
    parser.add_argument("--require-production-coverage", action="store_true",
                        help="require a protocol call to every public function in the runner policy libraries")
    args = parser.parse_args()
    source = None
    if not args.metadata_only:
        files = from_directory(args.upstream_root) if args.upstream_root else from_history()
        require(files is not None, "pinned source missing. Provide --upstream-root PATH or explicitly "
                "request --metadata-only for a local structural check.")
        source = validate(files)
        note_count = notes(ROOT, source)
    definitions, count, locks = inventory(ROOT, source)
    policies = check_production(ROOT, definitions, require_coverage=args.require_production_coverage)
    locations = vss.check(ROOT / "locations", source)
    vss.check_shapes(ROOT / "vss_shape", locations)
    vss.check_responses(ROOT / "vss_reader", locations)
    exceptions, translations = sdk_errors.check(ROOT, source)
    sites = surface.check(ROOT / "boundaries.tsv", locations, definitions, source)
    members = schema.check(ROOT / "members.tsv", source)
    fields = dto.check(ROOT / "fields", members)
    probe_fields = dto.check_probe_fields(ROOT / "worker_probes/specs/Lib.antt", source)
    routes = wire.check(ROOT / "routes", members, definitions, source)
    raw_operations = readers.check(ROOT, routes, source)
    fields += dto.check_incoming(ROOT / "incoming", members, {p for r in routes for p in (r.request, r.response)})
    fields += vss_payload.check(ROOT, members, locations)
    fields += adjacent.check(ROOT, members)
    agent_members, timeline_members = replay.check(ROOT, members, source)
    member_scope.check(ROOT / "member_scope.tsv", members)
    hooks, mapped = callbacks.check(ROOT / "callbacks.tsv", definitions, source)
    created, merged = telemetry.check(ROOT / "telemetry.tsv", definitions, source)
    delivery_sites, clients = delivery.check(ROOT / "deliveries.tsv", definitions, source)
    context_sites, uses = context_calls.check(ROOT / "context_calls.tsv", definitions, source)
    wrappers, direct, forwards, factories = server_calls.check(ROOT / "server_calls.tsv", definitions, source)
    accesses, metrics = telemetry.check_steps(ROOT / "step_telemetry.tsv", definitions, members, source)
    property_types = callbacks.property_names(ROOT / "property_items/specs/Lib.antt", source)
    if source is not None:
        callbacks.property_limits(ROOT / "property_values/specs/Lib.antt", source)
        methods, nodes, named, contexts = templates.check(ROOT, source)
    keys = context_keys(ROOT / "capabilities", source)
    regressions = cases(ROOT, definitions)
    if args.print_lock:
        require(source is not None, "reviewing a new baseline requires the pinned upstream source")
        print(json.dumps(locks, indent=2, sort_keys=True))
        return
    reviewed(ROOT, locks)
    if source is None:
        print("Local metadata only. To validate the original source files pass --upstream-root PATH.")
    else:
        print(f"Checked {FILE_COUNT} C# sources, {len(HELPERS)} Node helpers and {len(SCHEMAS)} embedded "
              f"schemas at actions/runner {COMMIT}.")
        print(f"Classified {sites} I/O call sites and checked {note_count} documentation ranges.")
        print(f"{methods} worker template methods reach {nodes} types, {named} properties "
              f"and {contexts} context entries.")
    print(f"{len(definitions)} protocol libraries, {sum(map(len, definitions.values()))} source-mapped "
          f"functions, {count} source ranges across libraries, {keys} context keys.")
    print(f"{len(routes)} direct operations, {sum(row.active for row in locations)} active VSS operations, "
          f"{len(members)} classified serialization declarations and {fields} typed field or enum contracts.")
    print(f"{exceptions} SDK exception classes and {translations} explicit key or attribute mappings.")
    print(f"{raw_operations} raw SDK operations mapped to response readers.")
    print(f"{created} job telemetry creation sites and {merged} queue merges mapped to contracts.")
    print(f"{delivery_sites} worker queue sites including {clients} client calls mapped to contracts.")
    print(f"{context_sites} context sites including {uses} calls mapped to contracts.")
    print(f"{wrappers} server methods, {direct} direct calls, {forwards} forwards and "
          f"{factories} service lookups mapped to contracts.")
    print(f"{accesses} step telemetry references with writers for all {metrics} step fields.")
    print(f"{agent_members} agent replacement fields and {timeline_members} timeline merge and repair fields.")
    print(f"{hooks} callback or converter sites, {mapped} mapped to contracts, "
          f"{property_types} property types checked in both directions, "
          f"{probe_fields} implicit connectivity fields.")
    print(f"{policies} production functions called by protocol models, {len(regressions)} mutation controls. "
          "Verify proofs and intentional regressions separately.")
    if args.require_production_coverage:
        print("All public functions in the runner policy libraries have protocol call sites.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError) as exc:
        sys.exit(f"protocol check failed: {exc}")
