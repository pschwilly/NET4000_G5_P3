# Contributing

Issues and pull requests are welcome.

1. Fork the repository and create a branch.
2. Make the change. [docs/extending.md](docs/extending.md) shows where things live.
3. Run the checks, which need neither Docker services nor the 5G stack:
   ```bash
   python3 -m unittest discover tests
   docker run --rm -v "$PWD":/mnt:ro koalaman/shellcheck:stable -x -S warning scripts/*.sh traffic/*.sh
   ```
4. If you touched the compose file, templates or scripts, also run `scripts/start.sh`, `scripts/status.sh` and a short experiment. Say in the pull request which host OS and kernel you used.

`tests/reference_decisions.json` pins the behaviour of the published controllers. If you change an algorithm on purpose, say so and update the affected test.

Do not commit `.env`, `cert/`, or anything in `results/`.
