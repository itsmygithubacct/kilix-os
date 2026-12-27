%global debug_package %{nil}
# The prebuilt Vosk library is shipped exactly as its makers published it.
%global __os_install_post %{nil}
%global __provides_exclude_from ^%{_prefix}/lib/kilix-dictation/.*$

Name:           kilix-dictation
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Offline dictation and reading aloud for Kilix
License:        GPL-3.0-only AND Apache-2.0
URL:            https://github.com/itsmygithubacct/kilix-voice
Source0:        kilix-dictation_%{version}.tar.xz
# The Debian source package leaves the prebuilt library out.
Source1:        vosk.whl
ExclusiveArch:  x86_64
BuildRequires:  unzip
Requires:       python3, espeak-ng, pulseaudio-utils

%description
The Kilix voice service together with Vosk and its small English model, which
run on the processor. Speech is recognised on this computer. Reading aloud uses
eSpeak. The microphone stays closed until you allow it with
kilix-stt --grant-consent.

%prep
%setup -q
unzip -p %{SOURCE1} vosk/libvosk.so > vosk/libvosk.so

%build

%install
l=%{buildroot}%{_prefix}/lib/kilix-dictation
install -d "$l/voicelib" "$l/vosk" %{buildroot}%{_bindir}
install -m 0755 kilix-stt kilix-tts kilix-voiced "$l/"
install -m 0644 VERSION "$l/"
install -m 0644 voicelib/*.py "$l/voicelib/"
install -m 0755 vosk/libvosk.so "$l/vosk/"
cp -r --no-preserve=mode,ownership vosk/small-en-us "$l/vosk/"
ln -s ../lib/kilix-dictation/kilix-stt ../lib/kilix-dictation/kilix-tts \
    ../lib/kilix-dictation/kilix-voiced %{buildroot}%{_bindir}/

%files
%license LICENSE debian/copyright
%{_bindir}/kilix-stt
%{_bindir}/kilix-tts
%{_bindir}/kilix-voiced
%{_prefix}/lib/kilix-dictation
