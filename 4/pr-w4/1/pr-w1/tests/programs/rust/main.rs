// Uses Rust's standard library: collections, files, numbers, time and a panic.
use std::collections::{BTreeMap, HashMap};
use std::fs::{self, File, OpenOptions};
use std::io::{self, BufRead, Read, Seek, SeekFrom, Write};
use std::time::{Duration, Instant, SystemTime};

fn files() -> io::Result<()> {
    fs::create_dir_all("/work/rust/a/b")?;
    let mut f = OpenOptions::new().read(true).write(true).create(true).truncate(true).open("/work/rust/a/x.txt")?;
    for i in 0..1000 { writeln!(f, "line {i}")?; }
    f.seek(SeekFrom::Start(5))?;
    let mut five = [0; 5];
    f.read_exact(&mut five)?;
    println!("{five:?} {}", f.metadata()?.len());
    f.set_len(20)?;
    OpenOptions::new().append(true).open("/work/rust/a/x.txt")?.write_all(b"the end")?;
    println!("{:?}", fs::read_to_string("/work/rust/a/x.txt")?);
    fs::rename("/work/rust/a/x.txt", "/work/rust/a/b/y.txt")?;
    fs::copy("/work/rust/a/b/y.txt", "/work/rust/z.txt")?;
    let mut names: Vec<_> = fs::read_dir("/work/rust")?.map(|e| e.map(|e| (e.file_name(), e.file_type().unwrap().is_dir()))).collect::<Result<_, _>>()?;
    names.sort();
    println!("{names:?}");
    println!("{:?}", File::open("/work/none").map_err(|e| e.kind()).err());
    println!("{:?}", fs::remove_dir("/work/rust").map_err(|e| e.kind()).err());
    println!("{}", File::open("/etc/passwd").is_err());
    fs::remove_dir_all("/work/rust")?;
    println!("{}", fs::exists("/work/rust")?);
    Ok(())
}

fn main() -> io::Result<()> {
    println!("{:?} {:?}", std::env::args().skip(1).collect::<Vec<_>>(), std::env::vars().collect::<Vec<_>>());
    let mut count: HashMap<String, u32> = HashMap::new();
    for line in io::stdin().lock().lines() {
        for w in line?.split_whitespace() { *count.entry(w.to_uppercase()).or_default() += 1; }
    }
    println!("{:?}", count.iter().collect::<BTreeMap<_, _>>());
    files()?;
    let mut x = 1u128;
    for i in 1..=30 { x *= i; }
    println!("{x} {:.17} {:e} {:?}", std::f64::consts::PI.sqrt(), 1e300_f64 * 1e10, "0.1".parse::<f32>());
    println!("{:?} {:?}", i32::MAX.checked_add(1), (-7_i64).rem_euclid(3));
    let start = Instant::now();
    std::thread::sleep(Duration::from_millis(20));
    println!("{} {}", start.elapsed() >= Duration::from_millis(20), SystemTime::now() > SystemTime::UNIX_EPOCH);
    if std::env::args().any(|a| a == "panic") {
        let v: Vec<i32> = Vec::new();
        println!("{}", v[std::env::args().count()]);
    }
    std::process::exit(3)
}
