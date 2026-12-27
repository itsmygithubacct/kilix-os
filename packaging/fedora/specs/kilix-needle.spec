Name:           kilix-needle
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Plain requests to Kilix
License:        MIT
URL:            https://github.com/itsmygithubacct/kilix-needle
Source0:        kilix-needle_%{version}.tar.xz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3, kilix-content

%description
Turns a request into one Kilix job. The command model is not included;
"kilix-needle install" downloads it on first use.

%prep
%setup -q

%build

%install
d=%{buildroot}%{_datadir}/kilix-needle
install -d "$d" %{buildroot}%{_bindir}
cp -a ./*.py needle_logs tools corpus-supplement kilix-needle kilix-desktop \
    commands-model.json commands-lfm3-model.json commands-tools.json needle3-model.json "$d/"
install -Dm 0644 -t "$d/router-model" router-model/router.json router-model/manifest.json
find "$d" -depth -name __pycache__ -type d -exec rm -rf {} +
chmod -R a+rX "$d"
chmod a+x "$d/kilix-needle" "$d/kilix-desktop"
ln -s ../share/kilix-needle/kilix-needle ../share/kilix-needle/kilix-desktop %{buildroot}%{_bindir}/

%files
%license LICENSE
%{_bindir}/kilix-needle
%{_bindir}/kilix-desktop
%{_datadir}/kilix-needle
