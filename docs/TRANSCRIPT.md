# PackPahra demo transcript

[Play the narrated demo](https://packpahra.opencormorant64.chatgpt.site/demo) · 3:52 · English

**0:00** Your coding assistant suggests a package. Should you install it? PackPahra checks before you decide.

**0:07** On GitHub, click Open the public dashboard. You can try all three examples without signing in.

**0:16** Start with Allow. This version of Lodash has no blocking advisory in the live check. We still need to inspect the archive.

**0:27** Now click Quarantine to check urllib3. A high-severity advisory flags this release for review. Its ID appears on the right.

**0:38** Finally, click Block. This version of Minimist has a critical advisory. The red result tells us why the release should be stopped.

**0:49** The top three rows are live metadata checks. The six below are saved examples from the full gateway. Let's see how it enforces those decisions.

**1:00** The gateway serves approved downloads. It withholds both quarantined and blocked releases.

**1:07** With Docker running, clone the repository and open the project folder.

**1:12** Run the judge script with the extended option. That one command starts nine services and checks six public releases.

**1:21** First, the test requests three npm archives. It checks the response, both digital signatures, and the audit chain.

**1:30** Next come three Python wheels, the watchlist tests, and a sandbox probe. Look for six out of six before opening the dashboard.

**1:40** Here's the approved Lodash release. The gateway checked the archive against its signed fingerprint, then sent those exact bytes to the client.

**1:52** Now compare the older version. XGBoost gives it a low risk score, but a high-severity advisory still puts the download on hold.

**2:04** For Minimist, a critical advisory triggers a block. The policy takes priority over the model score. The verdict ID lets a reviewer trace that decision.

**2:16** Our first Python example is IDNA. The gateway verifies the wheel’s name, version, and hash without running its code. All three match.

**2:28** A high-severity advisory puts urllib3 on hold. Python wheels follow policy rules. The npm model doesn’t score them.

**2:40** Critical advisories block this Django release. The client receives the reasons and a verdict ID. The wheel stays behind the gate.

**2:52** What if an agent invents a package name? We check a known project first, then try a made-up name.

**3:00** The Python Package Index confirms the name is missing. PackPahra saves it and checks again later.

**3:09** We simulate registration in both registries, without publishing a package.

**3:15** At ten days, the release is blocked. At forty days, it still needs review.

**3:22** Finally, we test the sandbox with a harmless probe. The process runs without root privileges and cannot open network sockets.

**3:32** The sandbox also limits memory, processes, and CPU time. It shares the host kernel, so this demonstration uses controlled test code.

**3:44** Our team designed PackPahra. Codex assisted implementation and testing. The evidence is on GitHub.
