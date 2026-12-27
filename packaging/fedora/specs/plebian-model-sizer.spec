Name:           plebian-model-sizer
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Estimate which local models a machine can run
License:        MIT
URL:            https://github.com/itsmygithubacct/kilix-system-monitor
Source0:        plebian-model-sizer_%{version}.tar.xz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3

%description
Reads memory, storage and NVIDIA GPU capacity and estimates which language and
speech models fit. It downloads nothing and keeps no record.

%prep
%setup -q

%build

%install
d=%{buildroot}%{_datadir}/plebian-model-sizer
install -d "$d/plebian-model-sizer" "$d/plebian-hardware" %{buildroot}%{_bindir}
install -m 0755 plebian-model-sizer/plebian-model-sizer "$d/plebian-model-sizer/"
cp -r plebian-model-sizer/src "$d/plebian-model-sizer/"
cp -r plebian-hardware/src "$d/plebian-hardware/"
ln -s ../share/plebian-model-sizer/plebian-model-sizer/plebian-model-sizer %{buildroot}%{_bindir}/

%files
%license debian/copyright
%{_bindir}/plebian-model-sizer
%{_datadir}/plebian-model-sizer
