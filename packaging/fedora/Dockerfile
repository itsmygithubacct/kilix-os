# Build environment for the Fedora packages.
FROM registry.fedoraproject.org/fedora:45
RUN dnf -q install -y --setopt=install_weak_deps=False \
        rpm-build rpmlint systemd-rpm-macros gcc make golang git-core \
        findutils tar xz unzip curl pkgconf-pkg-config procps-ng python3-devel \
        python3-sphinx python3-furo python3-sphinx-copybutton \
        python3-sphinx-inline-tabs python3-sphinxext-opengraph \
        libX11-devel libXrandr-devel libXinerama-devel libXcursor-devel \
        libXi-devel libXres-devel libxkbcommon-devel libxkbcommon-x11-devel \
        dbus-devel mesa-libGL-devel mesa-libEGL-devel libdrm-devel \
        fontconfig-devel libpng-devel lcms2-devel cairo-devel harfbuzz-devel \
        openssl-devel xxhash-devel simde-devel wayland-devel \
        wayland-protocols-devel zlib-ng-compat-devel pam-devel systemd-devel \
 && dnf -q clean all \
 && useradd -m -d /srv/build builder
