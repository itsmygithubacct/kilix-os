Name:           kilix-content
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Pinned content catalog for Kilix
License:        MIT
URL:            https://github.com/itsmygithubacct/kilix-content
Source0:        kilix-content_%{version}.tar.xz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3

%description
The catalog and installer behind Kilix add-ons, with the vendored licence
library beside them. Model files are not included.

%prep
%setup -q

%build

%install
install -d %{buildroot}%{_datadir}/kilix-content
cp -a src third_party %{buildroot}%{_datadir}/kilix-content/
find %{buildroot} -depth -name __pycache__ -type d -exec rm -rf {} +

%files
%license LICENSE
%{_datadir}/kilix-content
