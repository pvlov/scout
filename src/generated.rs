#![allow(dead_code)]

pub mod x86_64 {
    include!(concat!(env!("OUT_DIR"), "/x86_64_instructions.rs"));
}
