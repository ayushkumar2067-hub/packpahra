package packpahra
import rego.v1
test_clean if { action == "allow" with input as {"age_days":8,"risk_score":0.5} }
test_mal if { action == "block" with input as {"osv_malicious":true} }
test_name if { action == "block" with input as {"age_days":1,"hallucinated_name":true} }
test_hook if { action == "block" with input as {"install_script_reads_secrets":true,"install_script_network":true} }
test_high if { action == "block" with input as {"risk_score":0.81} }
test_mid if { action == "quarantine" with input as {"risk_score":0.8} }
test_new if { action == "quarantine" with input as {"age_days":1} }
test_unknown if { action == "quarantine" with input as {"age_days":null} }
test_diff if { action == "quarantine" with input as {"new_hosts":[],"new_email_addresses":["a"]} }
test_pending if { action == "quarantine" with input as {"sandbox_pending":true} }
test_trace_block if { action == "block" with input as {"sb_secret_reads":true,"sb_connect_attempts":true} }
test_trace_error if { action == "quarantine" with input as {"sb_failed":true} }
test_trace_network if { action == "quarantine" with input as {"sb_connect_attempts":true} }
test_trace_secret if { action == "quarantine" with input as {"sb_secret_reads":true} }
test_critical if { action == "block" with input as {"advisories":[{"id":"a","severity":"CRITICAL"}]} }
test_advisory_high if { action == "quarantine" with input as {"advisories":[{"id":"a","severity":"HIGH"}]} }
test_osv_down if { action == "quarantine" with input as {"osv_status":"osv_unavailable"} }
test_native if { action == "quarantine" with input as {"implicit_native_build":true} }

test_appeared if { action == "block" with input as {"previously_missing":true,"age_days":10} }
test_older_appearance if { action == "quarantine" with input as {"previously_missing":true,"age_days":30} }
test_wheel_startup if { action == "quarantine" with input as {"wheel_review":true,"age_days":60} }
test_wheel_yanked if { action == "quarantine" with input as {"yanked":true,"age_days":60} }
test_unknown_fixture_age if {
 decision == {"action":"quarantine","reasons":["publication date unknown"]} with input as {"age_days":null,"hallucinated_name":true}
}
