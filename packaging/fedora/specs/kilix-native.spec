%global debug_package %{nil}
%global native %{_prefix}/lib/kilix/native
%global __provides_exclude_from ^%{native}/.*$
%global __requires_exclude ^libkitty-pty-broker\\.so.*$

Name:           kilix-native
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Compiled helpers for the Kilix terminal
License:        GPL-3.0-only AND MIT
URL:            https://github.com/itsmygithubacct/kilix
Source0:        kilix-native_%{version}.tar.xz
ExclusiveArch:  x86_64
BuildRequires:  gcc, make, procps-ng, python3, zlib-ng-compat-devel

%description
Small C programs that Kilix uses, already built: kitty-pty-broker, which owns
the pseudo-terminals of panes so that they outlive the terminal window; the
durable store for settings; and the terminal screensavers.

%prep
%setup -q

%build
%set_build_flags
b=$PWD/build
make -C third_party/kitty-pty-broker BUILD_DIR="$b/broker" \
    CFLAGS="$CFLAGS -std=c11 -Wall -Wextra -Wpedantic -fPIC" all
make -C third_party/kilix-state BUILD_DIR="$b/state" CFLAGS="$CFLAGS" all
mkdir -p "$b/screensavers"
for source in config/screensavers/*.c; do
    $CC $CFLAGS -pthread -Ithird_party/kitty-framebuffer/include $LDFLAGS \
        -o "$b/screensavers/$(basename "$source" .c)" "$source" \
        third_party/kitty-framebuffer/src/kitty_framebuffer.c -lz
done

%check
%set_build_flags
b=$PWD/build
make -C third_party/kitty-pty-broker BUILD_DIR="$b/broker" \
    CFLAGS="$CFLAGS -std=c11 -Wall -Wextra -Wpedantic -fPIC" test
make -C third_party/kilix-state BUILD_DIR="$b/state" CFLAGS="$CFLAGS" test

%install
install -d %{buildroot}%{native}/screensavers
install -m 0755 build/broker/kitty-pty-broker %{buildroot}%{native}/
install -m 0755 build/broker/libkitty-pty-broker.so build/state/libkilix-state.so %{buildroot}%{native}/
install -m 0755 build/screensavers/* %{buildroot}%{native}/screensavers/

%files
%license LICENSE
%dir %{_prefix}/lib/kilix
%{native}
