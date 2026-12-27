Name:           kilix-ask
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Direct answers for plain questions
License:        GPL-3.0-only AND MIT
URL:            https://github.com/itsmygithubacct/kilix
Source0:        kilix-ask_%{version}.tar.xz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3, bash, iproute, kilix-content, kilix-engine
Recommends:     kilix-needle, kilix-volume, NetworkManager, tzdata

%description
Answers questions about the time, sums, units, weather and this computer
without a model. It is the first part of the "kilix ask" command; kilix-needle
handles requests that do something. It also carries what the kilix-os "kilix"
command needs for pane commands, "kilix pty" and the pane log viewer.

%prep
%setup -q

%build

%install
d=%{buildroot}%{_prefix}/lib/kilix-ask
install -d "$d/third_party/kilix-transcript-clean/src" "$d/third_party/kilix-content"
cp -r config scripts VERSION "$d/"
install -Dm 0644 third_party/kilix-telemetry/src/kilix_telemetry/sensors.py \
    "$d/third_party/kilix-telemetry/src/kilix_telemetry/sensors.py"
cp -r third_party/kilix-transcript-clean/src/kilix_transcript_clean "$d/third_party/kilix-transcript-clean/src/"
install -m 0755 answer "$d/answer"
install -m 0644 pty-functions.sh "$d/pty-functions.sh"
install -m 0755 debian/pty "$d/pty"
install -m 0755 debian/build-pty-broker.sh "$d/scripts/build-pty-broker.sh"
ln -s ../kilix/engine/lib/kitty "$d/src"
ln -s ../../../../etc/kilix-os/kilix.conf "$d/config/kitty.conf"
ln -s ../../../../share/kilix-content/src "$d/third_party/kilix-content/src"

%files
%license LICENSE
%{_prefix}/lib/kilix-ask
