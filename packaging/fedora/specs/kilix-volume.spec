Name:           kilix-volume
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Volume control for the terminal
License:        MIT
URL:            https://github.com/itsmygithubacct/kilix-tui-utils
Source0:        kilix-volume_%{version}.tar.xz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3, pulseaudio-utils

%description
Shows and changes the output volume through PulseAudio or PipeWire. The volume
widget of the Kilix terminal opens it.

%package -n kilix-tools
Summary:        Temperature, memory and pane tools for the terminal
Requires:       kilix-volume = %{version}-%{release}

%description -n kilix-tools
kilix-temps shows temperatures and fans, kilix-memory shows what uses memory,
and kilix-switch (also kilix-panes) lists the pages and panes of Kilix to pick,
rename or close one.

%prep
%setup -q

%build

%install
l=%{_prefix}/lib/kilix-volume
install -d "%{buildroot}$l/src" "%{buildroot}$l/tools" %{buildroot}%{_bindir}
cp -r src/kilix_tui src/kilix_desk src/kilix_rollout "%{buildroot}$l/src/"
cp -r tools/volume tools/temps tools/memory tools/switcher "%{buildroot}$l/tools/"
rm -rf "%{buildroot}$l"/tools/*/tests
launcher() {
    printf '#!/bin/sh\nexec python3 %s/tools/%s/main.py "$@"\n' "$l" "$2" > "%{buildroot}%{_bindir}/$1"
    chmod 755 "%{buildroot}%{_bindir}/$1"
}
launcher kilix-volume volume
launcher kilix-temps temps
launcher kilix-memory memory
launcher kilix-switch switcher
launcher kilix-panes switcher

%files
%license LICENSE
%{_bindir}/kilix-volume
%dir %{_prefix}/lib/kilix-volume
%dir %{_prefix}/lib/kilix-volume/src
%dir %{_prefix}/lib/kilix-volume/tools
%{_prefix}/lib/kilix-volume/src/kilix_tui
%{_prefix}/lib/kilix-volume/src/kilix_desk
%{_prefix}/lib/kilix-volume/tools/volume

%files -n kilix-tools
%license LICENSE
%{_bindir}/kilix-temps
%{_bindir}/kilix-memory
%{_bindir}/kilix-switch
%{_bindir}/kilix-panes
%{_prefix}/lib/kilix-volume/src/kilix_rollout
%{_prefix}/lib/kilix-volume/tools/temps
%{_prefix}/lib/kilix-volume/tools/memory
%{_prefix}/lib/kilix-volume/tools/switcher
