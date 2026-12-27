# The Kilix build of kitty. Everything is under /usr/lib/kilix/engine, so it can
# be installed beside Fedora's kitty. The source is the Debian release's own
# orig tarball, with its patches.
%global debug_package %{nil}
%global engine %{_prefix}/lib/kilix/engine
# Private libraries: no other package may depend on them.
%global __provides_exclude_from ^%{engine}/.*$

Name:           kilix-engine
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Terminal engine for Kilix
License:        GPL-3.0-only AND MIT AND Zlib AND Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND CC0-1.0 AND WTFPL
URL:            https://github.com/itsmygithubacct/kitty
Source0:        kilix-engine_%{version}.orig.tar.xz
Source1:        kilix-engine_%{version}-@DEBREV@.debian.tar.xz
ExclusiveArch:  x86_64
BuildRequires:  gcc, golang, ncurses, python3-devel, python3-sphinx, python3-furo
BuildRequires:  python3-sphinx-copybutton, python3-sphinx-inline-tabs, python3-sphinxext-opengraph
BuildRequires:  libX11-devel, libXrandr-devel, libXinerama-devel, libXcursor-devel, libXi-devel
BuildRequires:  libXres-devel, libxkbcommon-devel, libxkbcommon-x11-devel, dbus-devel
BuildRequires:  mesa-libGL-devel, mesa-libEGL-devel, libdrm-devel, fontconfig-devel, libpng-devel
BuildRequires:  lcms2-devel, cairo-devel, harfbuzz-devel, openssl-devel, xxhash-devel, simde-devel
BuildRequires:  wayland-devel, wayland-protocols-devel, zlib-ng-compat-devel
Requires:       python(abi) = %{python3_version}
# Opened at run time, so the automatic dependencies miss them.
Requires:       libglvnd-egl%{?_isa}, libwayland-cursor%{?_isa}, libwayland-egl%{?_isa}
Recommends:     libcanberra%{?_isa}

%description
The Kilix build of the kitty terminal emulator, which Kilix runs as its
rendering and terminal engine. Everything is installed under
/usr/lib/kilix/engine: nothing is placed on PATH.

%prep
%setup -q -a 1
while read -r name; do patch -s -p1 < "debian/patches/$name"; done < debian/patches/series
test -d vendor
test -f fonts/SymbolsNerdFontMono-Regular.ttf

%build
# setup.py configures, builds and installs in one step.

%install
%set_build_flags
export GOTOOLCHAIN=local GOFLAGS=-mod=vendor HOME="$PWD/.build-home" LC_ALL=C.UTF-8
export GOCACHE="$HOME/gocache"
mkdir -p "$HOME"
%{python3} setup.py linux-package --prefix %{buildroot}%{engine} --update-check-interval=0
rm -rf %{buildroot}%{engine}/share/doc/kitty/html
find %{buildroot}%{engine} -type d -name __pycache__ -prune -exec rm -rf {} +
# For the three optimisation levels the engine may run at. The files never
# change after the build, so Python need not compare them with their source.
%{python3} -m compileall -q -o 0 -o 1 -o 2 --invalidation-mode unchecked-hash \
    -s %{buildroot} %{buildroot}%{engine}/lib/kitty

%check
%{buildroot}%{engine}/bin/kitty --version | grep '^kitty '
%{buildroot}%{engine}/bin/kitten --version | grep '^kitten '

%files
%license LICENSE fonts/LICENSE-NerdFonts debian/copyright
%dir %{_prefix}/lib/kilix
%{engine}
