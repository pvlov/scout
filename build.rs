use quote::quote;
use serde::Deserialize;
use std::path::PathBuf;
use std::{env, fs};

const JSON_X86_INSTRUCTIONS_PATH: &'static str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/out/x86_64_instructions.json");

#[derive(Deserialize)]
struct RawInstruction {
    extension: String,
    html: String,
    opcodes: Vec<String>,
    tooltip: String,
    url: String,
}

fn main() {
    println!("cargo:rerun-if-changed={}", JSON_X86_INSTRUCTIONS_PATH);

    let json_content = fs::read_to_string(JSON_X86_INSTRUCTIONS_PATH)
        .expect("Failed to read x86_64_instructions.json - make sure to run 'just gen' before building the project!");
    let mut instructions: Vec<RawInstruction> =
        serde_json::from_str(&json_content).expect("Failed to parse x86_64_instructions.json");

    // Sort instructions for deterministic gen (+ compilation)
    instructions.sort_by(|a, b| a.opcodes.first().cmp(&b.opcodes.first()));

    let mut instruction_entries = Vec::new();
    let mut mnemonic_to_index = Vec::new();

    for (i, inst) in instructions.iter().enumerate() {
        let extension = &inst.extension;
        let html = &inst.html;
        let tooltip = &inst.tooltip;
        let url = &inst.url;
        let opcodes = &inst.opcodes;

        instruction_entries.push(quote! {
            Instruction {
                extension: #extension,
                opcodes: &[#(#opcodes),*],
                tooltip: #tooltip,
                url: #url,
                html: #html,
            }
        });

        for opcode in opcodes {
            let opcode_upper = opcode.to_ascii_uppercase();
            mnemonic_to_index.push((opcode_upper, i));
        }
    }

    // Sort mnemonics for deterministic output in match arms
    mnemonic_to_index.sort_by(|(a, _), (b, _)| a.cmp(b));

    let match_arms = mnemonic_to_index.iter().map(|(mnemonic, index)| {
        quote! { #mnemonic => Some(&INSTRUCTIONS[#index]) }
    });

    let tokens = quote! {
        /// Represents an x86_64 instruction.
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
        pub struct Instruction {
            pub extension: &'static str,
            pub opcodes: &'static [&'static str],
            pub tooltip: &'static str,
            pub url: &'static str,
            pub html: &'static str,
        }

        /// Static list of all x86_64 instructions.
        pub static INSTRUCTIONS: &[Instruction] = &[
            #(#instruction_entries),*
        ];

        impl Instruction {
            /// Tries to look up an instruction by its mnemonic (case-insensitive).
            pub fn try_from_mnemonic(mnemonic: &str) -> Option<&'static Instruction> {
                match mnemonic.to_ascii_uppercase().as_str() {
                    #(#match_arms,)*
                    _ => None,
                }
            }
        }
    };

    let syntax_tree = syn::parse2(tokens).expect("Failed to parse generated code");
    let formatted = prettyplease::unparse(&syntax_tree);

    let out_dir = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR must be set by Cargo"));
    let out_path = out_dir.join("x86_64_instructions.rs");
    fs::write(out_path, formatted).expect("Failed to write generated x86_64_instructions.rs");
}
