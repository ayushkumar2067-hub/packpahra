package packpahra
import rego.v1

deny contains "known malicious package (OSV MAL advisory)" if input.osv_malicious
deny contains "AI-hallucinated package name published in the last 30 days" if {
 input.hallucinated_name
 is_number(input.age_days)
 input.age_days < 30
}
deny contains "install script reads secrets and contacts a network host" if {
 input.install_script_reads_secrets
 input.install_script_network
}
deny contains sprintf("risk score %.2f exceeds 0.80", [input.risk_score]) if input.risk_score > 0.8
hold contains "version published less than 7 days ago" if { is_number(input.age_days); input.age_days < 7 }
hold contains "publication date unknown" if input.age_days == null
hold contains "new outbound host or email address since the previous version" if count(input.new_hosts) + count(input.new_email_addresses) > 0
hold contains "risk score above 0.50 and at most 0.80" if {
 input.risk_score > 0.5
 input.risk_score <= 0.8
}
hold contains "sandbox result pending" if input.sandbox_pending

action := "block" if count(deny) > 0
else := "quarantine" if count(hold) > 0
else := "allow"
decision := {"action":action, "reasons":array.concat(sort(deny),sort(hold))}

deny contains "sandbox observed a secret path and a network attempt" if {
 input.sb_secret_reads
 input.sb_connect_attempts
}
hold contains "sandbox observed a secret path" if input.sb_secret_reads
hold contains "sandbox observed a network attempt" if input.sb_connect_attempts
hold contains "sandbox could not complete the trace" if input.sb_failed

deny contains sprintf("critical OSV advisory %s", [a.id]) if {
 some a in input.advisories
 a.severity == "CRITICAL"
}
hold contains sprintf("high severity OSV advisory %s", [a.id]) if {
 some a in input.advisories
 a.severity == "HIGH"
}
hold contains "OSV check unavailable" if input.osv_status == "osv_unavailable"
hold contains "implicit native build requires manual review" if input.implicit_native_build

deny contains "previously missing agent suggestion appeared as a new release" if {
 input.previously_missing
 is_number(input.age_days)
 input.age_days < 30
}
hold contains "previously missing agent suggestion requires review" if {
 input.previously_missing
 input.age_days >= 30
}
hold contains "wheel contains startup hooks or executable payloads requiring review" if input.wheel_review
hold contains "release withdrawn by PyPI publisher" if input.yanked
