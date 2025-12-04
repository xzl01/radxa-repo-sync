Name:           sync-mirror
Version:        2.0.0
Release:        1%{?dist}
Summary:        GitHub Artifacts Sync Mirror Tool

License:        MIT
URL:            https://github.com/yourname/sync-mirror
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch
Requires:       python3
Requires:       python3-requests
Requires:       rdfind
Recommends:     aria2

%description
Download GitHub artifacts from releases and sync to local mirror.
Features include aria2c acceleration, automatic retry, and
deduplication with rdfind.

%prep
%setup -q

%install
mkdir -p %{buildroot}/opt/sync-mirror
mkdir -p %{buildroot}/etc/sync-mirror
mkdir -p %{buildroot}%{_unitdir}

install -m 755 sync.py %{buildroot}/opt/sync-mirror/
install -m 755 sync.sh %{buildroot}/opt/sync-mirror/
install -m 644 repos.txt %{buildroot}/etc/sync-mirror/repos.txt.example
install -m 644 sync-mirror.service %{buildroot}%{_unitdir}/
install -m 644 sync-mirror.timer %{buildroot}%{_unitdir}/

# Create symlink for repos.txt
ln -sf /etc/sync-mirror/repos.txt %{buildroot}/opt/sync-mirror/repos.txt

%post
%systemd_post sync-mirror.timer
echo "To enable automatic sync every 8 hours, run:"
echo "  sudo systemctl enable --now sync-mirror.timer"

%preun
%systemd_preun sync-mirror.timer sync-mirror.service

%postun
%systemd_postun_with_restart sync-mirror.timer

%files
%dir /opt/sync-mirror
%dir /etc/sync-mirror
/opt/sync-mirror/sync.py
/opt/sync-mirror/sync.sh
/opt/sync-mirror/repos.txt
/etc/sync-mirror/repos.txt.example
%{_unitdir}/sync-mirror.service
%{_unitdir}/sync-mirror.timer

%changelog
* Wed Dec 04 2024 Your Name <your.email@example.com> - 2.0.0-1
- Initial RPM release
- Added aria2c acceleration support
- Added retry mechanism with exponential backoff
- Added logging system
- Added rdfind deduplication
