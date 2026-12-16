# Build environment for the release packages: Debian 13, plus Go from backports.
FROM debian:trixie
RUN echo 'deb http://deb.debian.org/debian trixie-backports main' \
        > /etc/apt/sources.list.d/backports.list \
 && apt-get -q update \
 && DEBIAN_FRONTEND=noninteractive apt-get -q install -y --no-install-recommends \
        build-essential ca-certificates curl debhelper devscripts fakeroot git \
        golang-1.27-go lintian pkgconf procps python3 python3-dev xz-utils \
        python3-sphinx furo python3-sphinx-copybutton python3-sphinx-inline-tabs \
        python3-sphinxext-opengraph \
        libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev \
        libxres-dev libxkbcommon-dev libxkbcommon-x11-dev libx11-xcb-dev \
        libdbus-1-dev libgl1-mesa-dev libegl-dev libdrm-dev libfontconfig-dev \
        libpng-dev liblcms2-dev libcairo2-dev libharfbuzz-dev libssl-dev \
        libxxhash-dev libsimde-dev libwayland-dev wayland-protocols zlib1g-dev \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -m -d /srv/build builder
