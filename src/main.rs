mod generated;

use anyhow::{Context, Result};
use clap::Parser;
use object::Object;
use std::fs;
use std::path::PathBuf;

use crate::generated::x86_64::Instruction;

#[derive(Parser, Debug)]
#[command(author, version, about, long_about = None)]
struct Args {
    /// Path to the ELF file to analyze
    #[arg(value_name = "FILE")]
    elf_path: PathBuf,
}

fn main() -> Result<()> {
    let args = Args::parse();
    let file_data = fs::read(&args.elf_path)
        .with_context(|| format!("Failed to read file: {:?}", args.elf_path))?;

    let obj_file = object::File::parse(&*file_data).context("Failed to parse ELF file")?;

    println!("Analyzed file: {:?}", args.elf_path);
    let arch = obj_file.architecture();
    println!("Architecture: {:?}", arch);

    let x = Instruction::try_from_mnemonic("add").expect("expect 'add' to be found!");

    println!("{:?}", x);

    Ok(())
}
