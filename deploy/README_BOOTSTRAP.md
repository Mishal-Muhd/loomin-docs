# Bootstrap Package Structure

```
deploy/
├── docker/
│   └── docker-compose.yml        # Orchestrates all 3 containers
├── scripts/
│   ├── setup.sh                  # Run this on the RHEL 9 VM
│   └── save_images.sh            # Run this on internet machine first
├── rpms/                         # Drop RHEL 9 Docker RPMs here
│   ├── containerd.io-*.rpm
│   ├── docker-ce-*.rpm
│   ├── docker-ce-cli-*.rpm
│   └── docker-compose-plugin-*.rpm
├── images/                       # Drop .tar Docker images here
│   ├── ollama_ollama_latest.tar
│   ├── python_3.11-slim.tar
│   ├── node_20-alpine.tar
│   ├── nginx_alpine.tar
│   ├── loomin-docs-backend_latest.tar
│   └── loomin-docs-frontend_latest.tar
├── weights/                      # Ollama model blobs
│   ├── sha256-<hash>             # GGUF blob files
│   └── manifests/
│       └── registry.ollama.ai/
│           └── library/
│               ├── llama3/
│               └── mistral/
├── models/
│   └── embeddings/
│       └── all-MiniLM-L6-v2/    # Sentence-transformer model files
├── Modelfile.llama3              # Custom Ollama model profile
└── Modelfile.mistral
```

## Quick Start (Air-Gapped RHEL 9 VM)

```bash
sudo bash deploy/scripts/setup.sh
```

That's it. See the main README.md for full details.
