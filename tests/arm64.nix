# On an x86-64 Linux machine, a shell in which the tests' scripts build for arm64 Linux and run that in qemu:
#
#   nix-shell tests/arm64.nix --run 'COMPILE=1 tests/spec.sh'
#
# The programs are static, with musl. `native_tests.blood` runs with tests/native.sh, as `blood test` has no target.
let
  nixpkgs = fetchTarball {
    url = "https://github.com/NixOS/nixpkgs/archive/c555305170f8bdcc9d420912c04cdf3d6d61d08c.tar.gz";
    sha256 = "sha256-P2MPChVGraSc3Lt8RCUpTwu07reSinLxqmVV/rzq2io=";
  };
  pkgs = import nixpkgs { system = "x86_64-linux"; };
  # Not a cross toolchain, which would have to be built: these are in the binary cache.
  arm = import nixpkgs { system = "aarch64-linux"; };
  llvm = pkgs.llvmPackages;
  # Blood wants one folder with the C library, the kernel's headers and what GCC adds to programs.
  sysroot = pkgs.runCommand "musl-arm64" { } ''
    mkdir -p $out/lib $out/include
    ln -s . $out/usr
    cp -r --no-preserve=mode ${arm.musl.out}/lib/. ${arm.gcc-unwrapped}/lib/gcc/*/*/*.[ao] $out/lib/
    cp -rL --no-preserve=mode ${arm.musl.dev}/include/. ${arm.linuxHeaders}/include/. $out/include/
  '';
in
pkgs.mkShellNoCC {
  packages = [ llvm.clang-unwrapped llvm.lld llvm.llvm pkgs.qemu-user pkgs.wabt pkgs.wasm-tools pkgs.nodejs pkgs.python3 pkgs.git ];
  BLOOD_CC = "${llvm.clang-unwrapped}/bin/clang";
  BLOOD_LIBLLVM = "${pkgs.lib.getLib llvm.libllvm}/lib/libLLVM.so";
  BLOOD_MUSL_SYSROOT = sysroot;
  CLANG_NO_DEFAULT_CONFIG = "1";
  # For the scripts: what to build for, and what runs it.
  TARGET = "aarch64-unknown-linux-musl";
  RUN = "qemu-aarch64";
}
