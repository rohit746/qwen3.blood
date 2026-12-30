# Security

## Reporting a problem

Please do not put the details of a security problem in a public issue.
[Open an issue](https://github.com/rohit746/qwen3.blood/issues/new) that only says you have one to report, and we will
agree on a private way to share the rest.

Only the newest commit on `main` gets fixes.

## What to know before running it

- This is an experiment on a pre-alpha language. It has had no security audit.
- The server has no password and no encryption. By default only programs on the same Mac can connect. With
  `--host 0.0.0.0`, everyone on the network can.
- The engine calls Metal, Accelerate and Core ML directly, so parts of it work on raw memory. Use model files only from
  sources you trust.
