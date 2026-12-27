Name:           tmux-cli
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Tmux command line for humans and programs
License:        MIT
URL:            https://github.com/itsmygithubacct/tmux-cli
Source0:        tmux-cli_%{version}.tar.xz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3, bash, tmux

%description
tb reads, writes and manages tmux sessions with stable exit codes and an
optional JSON envelope.

%prep
%setup -q

%build

%install
d=%{buildroot}%{_datadir}/tmux-cli
install -d "$d/bin" %{buildroot}%{_bindir}
install -m 0755 tb.py "$d/tb.py"
install -m 0755 bin/ttyd_wrap.sh "$d/bin/ttyd_wrap.sh"
cp -a lib "$d/lib"
find "$d" -depth -name __pycache__ -type d -exec rm -rf {} +
ln -s ../share/tmux-cli/tb.py %{buildroot}%{_bindir}/tb

%files
%license LICENSE
%doc docs/tb.md
%{_bindir}/tb
%{_datadir}/tmux-cli
