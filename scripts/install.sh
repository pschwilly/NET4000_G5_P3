#!/usr/bin/env bash
# Install host dependencies at the versions this project was built with.
#   scripts/install.sh --check   report what is missing, change nothing
#   scripts/install.sh           install what is missing (uses sudo)
# Docker or gtp5g already present at a working version is left alone.
set -euo pipefail

DOCKER_VERSION=28.1.1
DOCKER_MIN=28.1.0
COMPOSE_VERSION=2.36.1
COMPOSE_MIN=2.36.0          # first release with "interface_name"
COMPOSE_SHA256_x86_64=8c410e789d3fa688201170a8efb52048ee0dcb0d4cde44ce92a1bb6949f49fcb
GTP5G_VERSION=0.9.16        # other versions caused kernel crashes in this project
GTP5G_COMMIT=8d723c29fc0de3eeeff3e9a91132838579e8ee1b

CHECK=0
case "${1:-}" in
    --check) CHECK=1 ;;
    "") ;;
    *) echo "Usage: $0 [--check]" >&2; exit 2 ;;
esac

missing=0
ok()   { echo "  ok       $*"; }
need() { echo "  MISSING  $*"; missing=1; }
at_least() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -1)" = "$2" ]; }

docker_version()  { dockerd --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true; }
compose_version() { docker compose version --short 2>/dev/null | sed 's/^v//' || true; }
gtp5g_version()   { modinfo -F version gtp5g 2>/dev/null || true; }

. /etc/os-release
[ "$(uname -m)" = x86_64 ] || { echo "Only x86_64 is supported." >&2; exit 1; }
echo "Host: $PRETTY_NAME, kernel $(uname -r)"
if [ "$ID $VERSION_ID" != "ubuntu 20.04" ]; then
    echo "  note     this project was only run on Ubuntu 20.04 with kernel 5.4"
fi

PACKAGES=(ca-certificates curl git make gcc gettext-base openssl python3 kmod "linux-headers-$(uname -r)")
absent=()
for p in "${PACKAGES[@]}"; do
    [[ "$(dpkg-query -W -f='${Status}' "$p" 2>/dev/null)" = *'install ok installed' ]] || absent+=("$p")
done
if [ ${#absent[@]} -eq 0 ]; then ok "apt packages"; else need "apt packages: ${absent[*]}"; fi

v=$(docker_version);  have_docker=0
if [ -n "$v" ] && at_least "$v" "$DOCKER_MIN"; then have_docker=1; ok "Docker Engine $v"; else need "Docker Engine >= $DOCKER_MIN (found: ${v:-none})"; fi
v=$(compose_version); have_compose=0
if [ -n "$v" ] && at_least "$v" "$COMPOSE_MIN"; then have_compose=1; ok "Docker Compose $v"; else need "Docker Compose >= $COMPOSE_MIN (found: ${v:-none})"; fi
v=$(gtp5g_version);   have_gtp5g=0
if [ "$v" = "$GTP5G_VERSION" ]; then have_gtp5g=1; ok "gtp5g $v"; else need "gtp5g $GTP5G_VERSION for this kernel (found: ${v:-none})"; fi
if docker info >/dev/null 2>&1; then ok "docker usable by $USER"; else need "docker access for $USER"; fi

if [ $CHECK -eq 1 ]; then
    if [ $missing -eq 0 ]; then echo "All dependencies are present."; else echo "Run scripts/install.sh to install what is missing."; fi
    exit $missing
fi

if [ ${#absent[@]} -gt 0 ]; then
    sudo apt-get update
    sudo apt-get install -y "${absent[@]}"
fi

if [ $have_docker -eq 0 ]; then
    if [ -n "$(docker_version)" ]; then
        echo "Docker $(docker_version) is too old. Upgrade it yourself, so running containers are not disturbed." >&2
        exit 1
    fi
    sudo install -m 0755 -d /etc/apt/keyrings
    sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
        | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
    sudo apt-get update
    pkg="5:${DOCKER_VERSION}-1~ubuntu.${VERSION_ID}~${VERSION_CODENAME}"
    sudo apt-get install -y "docker-ce=$pkg" "docker-ce-cli=$pkg" containerd.io docker-buildx-plugin
fi

if [ $have_compose -eq 0 ]; then
    # Docker's apt repository for Ubuntu 20.04 stops at 2.35.1, which is too old.
    tmp=$(mktemp)
    curl -fsSL "https://github.com/docker/compose/releases/download/v${COMPOSE_VERSION}/docker-compose-linux-x86_64" -o "$tmp"
    echo "$COMPOSE_SHA256_x86_64  $tmp" | sha256sum -c -
    sudo install -D -m 0755 "$tmp" /usr/local/lib/docker/cli-plugins/docker-compose
    rm -f "$tmp"
fi

if [ $have_gtp5g -eq 0 ]; then
    src=$(mktemp -d)
    git clone -q --depth 1 -b "v$GTP5G_VERSION" https://github.com/free5gc/gtp5g.git "$src"
    [ "$(git -C "$src" rev-parse HEAD)" = "$GTP5G_COMMIT" ] || { echo "Unexpected gtp5g commit" >&2; exit 1; }
    make -C "$src"
    sudo make -C "$src" install
    rm -rf "$src"
fi
sudo modprobe gtp5g
echo gtp5g | sudo tee /etc/modules-load.d/gtp5g.conf >/dev/null

if ! docker info >/dev/null 2>&1; then
    sudo usermod -aG docker "$USER"
    echo "Added $USER to the docker group (this grants root-level access). Log out and back in."
fi
echo "Done. Check with: scripts/install.sh --check"
