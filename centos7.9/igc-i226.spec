%global kver 3.10.0-1160.el7.x86_64
%global debug_package %{nil}
%global _rpmformat 4
%global _binary_payload w9.gzdio
%global _binary_filedigest_algorithm 8
%global _source_filedigest_algorithm 8
%global __strip /bin/true
%global __objdump /bin/true

Name:           igc-i226
Version:        0.0.1
Release:        1.el7
Summary:        Intel I226-V igc driver for kernel %{kver}
License:        GPLv2
BuildArch:      x86_64
AutoReqProv:    no

%description
Precompiled Intel I226-V (PCI 8086:125c) igc driver for the original
CentOS 7.9 kernel 3.10.0-1160.el7.x86_64. No compilation is required.

Build it from the directory that contains the compiled igc.ko:

    rpmbuild -bb --define "_specdir $PWD" igc-i226.spec

%prep

%build

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}/lib/modules/%{kver}/extra
mkdir -p %{buildroot}/etc/modules-load.d
install -m 0644 '%{_specdir}/igc.ko' \
    %{buildroot}/lib/modules/%{kver}/extra/igc.ko
printf 'igc\n' > %{buildroot}/etc/modules-load.d/igc.conf

%pre
if [ "$(uname -r)" != "%{kver}" ]; then
    echo "This package requires running kernel %{kver}." >&2
    echo "Current kernel is $(uname -r)." >&2
    exit 1
fi

%post
/sbin/depmod -a %{kver}
if [ "$1" -eq 1 ]; then
    /sbin/modprobe igc >/dev/null 2>&1 || :
fi

%postun
if [ "$1" -eq 0 ]; then
    /sbin/depmod -a %{kver}
fi

%files
%defattr(0644,root,root,-)
/lib/modules/%{kver}/extra/igc.ko
/etc/modules-load.d/igc.conf
