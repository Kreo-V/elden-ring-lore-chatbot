# Ranni and Melina voices on Ubuntu EC2

The original character `.pth` weights and matching `.index` files work with the pinned CPU RVC runtime on Linux. They are not converted or retrained. The Windows-only speech stage is replaced with Piper 1.8.0 and the `en_US-lessac-medium` base voice. This changes delivery/accent; the supplied character model still controls converted timbre.

## Components

- The existing `elden-ring-chatbot` container serves the website and proxies voice requests to localhost:8010.
- A separate `elden-ring-voice` container shares that container's network namespace. It binds only to loopback, publishes no ports, and has no access to the Groq key.
- Character weights are mounted read-only from `data/voices/{ranni,melina}/{model.pth,model.index}`. These private files remain excluded from Git and Docker image builds.
- Worker Python scripts are mounted read-only from the host's `voice/` directory so code patches do not require reinstalling the runtime.
- Piper and RVC run in sequential child processes. Each exits after a clip to release model memory. One conversion runs at a time and repeated clips are cached.
- The startup script defaults to a **160-character spoken preview and a four-second audio cap on the 2 GiB demo server**, with 1,750 MiB worker RAM and up to 3 GiB combined RAM/swap. Long answers use their first two sentences; overlong sentences are shortened at a word boundary. The complete written answer stays visible.
- Base audio is bounded near a quiet point before RVC conversion. The final PCM output is also capped and fades to silence over 180 ms, avoiding a hard stop and avoiding conversion of an entire long reply.
- Swap must actually exist on the host to provide the additional allowance. Full paragraphs were not reliable on this host. This is a restricted academic demo, not concurrent low-latency narration.

## Build and run

Transfer the project code and the four model files privately to a directory on EC2. Run from that directory:

```bash
sudo docker build -f Dockerfile.voice -t elden-ring-voice .
bash voice/prepare_swap.sh
bash voice/start_aws.sh
```

The Dockerfile installs CPU-only Torch, checks out RVC revision `be1f41915e77c9fecea89ec26abd6722d99c458b`, verifies shared analysis weights by SHA-256, and installs Piper into a separate virtual environment. It downloads the Piper base-voice model at build time.

For an existing 2 GiB instance without swap, `prepare_swap.sh` creates a private 2 GiB `/swap-voice` file and registers it in `/etc/fstab`. It leaves existing swap alone and refuses to overwrite an existing file. This consumes disk space and can make inference slower; it does not increase physical RAM or resize the instance.

Check discovery through the application:

```bash
curl http://localhost/api/voices
sudo docker logs --tail 60 elden-ring-voice
sudo docker stats --no-stream elden-ring-chatbot elden-ring-voice
```

Select Ranni or Melina in the web UI and use Listen for a short answer first. Leave automatic narration off until resource use and latency have been measured. A model/file health check is not proof of successful audio inference; test both characters.

## Observed EC2 results — November 4, 2026

On the existing 2 GiB CPU-only server with 2 GiB swap, both original character model pairs produced non-silent 48 kHz PCM WAVs through `/api/voice`: a 3.68-second Ranni clip took 108.49 seconds, and a 3.06-second Melina clip took 96.10 seconds. These are short smoke tests, not throughput or voice-similarity benchmarks.

The initial 1 GiB worker cap caused an out-of-memory kill. A 1,400 MiB allowance allowed both short tests. A normal paragraph later hit memory limits and, after checkpoint/section optimizations, exceeded the 280-second conversion deadline. A later short clip took 215.70 seconds while the constrained server was under load. **Do not claim full-answer narration or fast generation is verified on 2 GiB.** The final demo uses the bounded two-sentence/four-second preview instead of full narration; the user chose to keep the existing instance.

For full narration, test a larger instance and a separate longer-audio configuration first. A 4 GiB host is a suggested starting point, not a measured guarantee. No resize was performed. Re-run both smoke tests and a paragraph test before increasing practical narration limits.

The worker uses the existing API contract and browser player. The first request may take longer because inference libraries initialize and compile kernels. Long requests may exceed the API's timeout; use short answers on a CPU-only server. A failed or timed-out conversion must not be described as successful deployment.

## Restart and maintenance

```bash
sudo docker restart elden-ring-voice
```

After restarting or recreating the web container, recreate the voice container with `voice/start_aws.sh` to ensure it attaches to the web container's current network namespace. After changing mounted worker Python files, restart the voice container. Rebuild the image for dependency or base-model changes. The web image still needs rebuilding for durable web/backend updates.

Do not upload private models or `.env` files to GitHub. Review the licenses bundled with Piper, its base voice, RVC, and your supplied character weights before redistribution. This deployment does not grant ownership of character voices or promise identical performance to Windows Zira.
