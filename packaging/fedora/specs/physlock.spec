# Fedora has no physlock. It is the screen lock of kilix-os: a text screen on a
# console of its own, which also blocks switching to another console.
%global debug_package %{nil}

Name:           physlock
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Lightweight Linux console locking tool
License:        GPL-2.0-or-later
URL:            https://github.com/xyb3rt/physlock
Source0:        physlock_%{version}.orig.tar.gz
Source1:        physlock.pam
ExclusiveArch:  x86_64
BuildRequires:  gcc, make, pam-devel, systemd-devel
Requires:       pam

%description
Locks the text consoles of a Linux machine and asks for the password of the
user who is logged in on the current one.

%prep
%setup -q

%build
%set_build_flags
make V=1 HAVE_SYSTEMD=1 CFLAGS="$CFLAGS" LDFLAGS="$LDFLAGS"

%install
# Not "make install", which needs root.
install -Dm 0755 physlock %{buildroot}%{_bindir}/physlock
sed 's/VERSION/%{version}/g' physlock.1 | install -Dm 0644 /dev/stdin %{buildroot}%{_mandir}/man1/physlock.1
install -Dm 0644 %{SOURCE1} %{buildroot}%{_sysconfdir}/pam.d/physlock

%files
%license LICENSE
# Setuid: it opens a console, blocks switching and checks a password.
%attr(4755,root,root) %{_bindir}/physlock
%{_mandir}/man1/physlock.1*
%config(noreplace) %{_sysconfdir}/pam.d/physlock
