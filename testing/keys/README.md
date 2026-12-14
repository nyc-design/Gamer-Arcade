# Test keys

`test-1` is an Ed25519 key pair that signs commands in tests only. `test-1.seed` is the 32-byte private seed and `test-1.pub` the public key, both base64. It is public on purpose, so no released agent may trust it: the agent accepts it only when its configuration file adds it.
