# Adapted from the original script on 16/04/2025 from the compiler explorer project at commit 532bbe62b6a1aba3d3c7527576268d4d08e0ca11. The following code is licensed per the original license (see below).

# BSD 2-Clause License

# Copyright (c) 2012-2022, Compiler Explorer Authors
# All rights reserved.

# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:

# 1. Redistributions of source code must retain the above copyright notice, this
#    list of conditions and the following disclaimer.

# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.

# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

# /// script
# dependencies = [
#    "beautifulsoup4"
# ]
# ///

import argparse
import json
import os
import re
import sys
import tarfile
import urllib.parse
import urllib.request

try:
    from bs4 import BeautifulSoup
except ImportError:
    raise ImportError("Please install BeautifulSoup (apt-get install python3-bs4 or pip install beautifulsoup4 should do it)")

parser = argparse.ArgumentParser(description='Docenizes HTML version of the official Intel Asm PDFs')
parser.add_argument('-i', '--inputfolder', type=str,
                    help='Folder where the input files reside as .html. Default is ./asm-docs/',
                    default='asm-docs')
parser.add_argument('-o', '--outputpath', type=str, help='Final path of the .json file. Default is ./asm-docs-amd64.json',
                    default='./asm-docs-amd64.json')
parser.add_argument('-d', '--downloadfolder', type=str,
                    help='Folder where the archive will be downloaded and extracted', default='asm-docs')

MAX_DESC_PARAS = 5
STRIP_PREFIX = re.compile(r'^(([0-9a-fA-F]{2}|m64|NP|(REX|E?VEX\.)[.0-9A-Z]*|/[0-9a-z]+|[a-z]+)\b\s*)*')
INSTRUCTION_RE = re.compile(r'^([A-Z][A-Z0-9]+)\*?(\s+|$)')

UNPARSEABLE_INSTR_NAMES = ['PSRLW:PSRLD:PSRLQ', 'PSLLW:PSLLD:PSLLQ', 'MOVBE']
IGNORED_FILE_NAMES = [
    "EADD", "EACCEPT", "EAUG", "EACCEPTCOPY", "EDECVIRTCHILD", "EINCVIRTCHILD", "EINIT",
    "ELDB:ELDU:ELDBC:ELDUC", "EMODPE", "EMODPR", "EMODT", "ERDINFO", "ESETCONTEXT",
    "ETRACKC", "EBLOCK", "ECREATE", "EDBGRD", "EDBGWR", "EENTER", "EEXIT", "EEXTEND",
    "EGETKEY", "ELDB", "ELDU", "ENCLS", "ENCLU", "EPA", "EREMOVE", "EREPORT", "ERESUME",
    "ETRACK", "EWB", "INVEPT", "INVVPID", "VMCALL", "VMCLEAR", "VMFUNC", "VMLAUNCH",
    "VMLAUNCH:VMRESUME", "VMPTRLD", "VMPTRST", "VMREAD", "VMRESUME", "VMWRITE", "VMXOFF",
    "VMXON", "INVLPG", "LAHF", "RDMSR", "SGDT", "MONITOR", "MOVDQ2Q", "MFENCE",
]
IGNORED_DUPLICATES = [
    'MOV-1', 'MOV-2', 'CMPSD', 'MOVQ', 'MOVSD', 
    'VPBROADCASTB:VPBROADCASTW:VPBROADCASTD:VPBROADCASTQ',
    "VGATHERDPS:VGATHERDPD", "VGATHERQPS:VGATHERQPD",
    "VPGATHERDD:VPGATHERQD", "VPGATHERDQ:VPGATHERQQ",
]

ARCHIVE_URL = "https://www.felixcloutier.com/x86/x86.tbz2"
ARCHIVE_NAME = "x86.tbz2"

class Instruction(object):
    def __init__(self, name, names, tooltip, body, extension="base"):
        self.name = name
        self.names = names
        self.tooltip = tooltip.rstrip(': ,')
        self.body = body
        self.extension = extension

def get_url_for_instruction(instr):
    return f"https://www.felixcloutier.com/x86/{urllib.parse.quote(instr.name)}.html"

def download_asm_doc_archive(downloadfolder):
    if not os.path.exists(downloadfolder):
        os.makedirs(downloadfolder)
    archive_name = os.path.join(downloadfolder, ARCHIVE_NAME)
    print("Downloading archive...")
    urllib.request.urlretrieve(ARCHIVE_URL, archive_name)

def extract_asm_doc_archive(downloadfolder, inputfolder):
    print("Extracting file...")
    tar = tarfile.open(os.path.join(downloadfolder, ARCHIVE_NAME))
    tar.extractall(path=inputfolder)

def strip_non_instr(i):
    return STRIP_PREFIX.sub('', i)

def instr_name(i):
    match = INSTRUCTION_RE.match(strip_non_instr(i))
    if match:
        return match.group(1)

def get_description_paragraphs(document_soup):
    # Try finding the header by ID (case insensitive)
    description_header = document_soup.find(id=re.compile(r'^description$', re.I))
    if not description_header:
        return []
    
    paragraphs = []
    # Find all following siblings that are tags, stop if we hit another header
    for sibling in description_header.find_next_siblings():
        if sibling.name in ['h2', 'h3']:
            break
        if sibling.name == 'p':
            txt = sibling.get_text().strip()
            if len(txt) > 5: # Lowered threshold to catch shorter descriptions
                paragraphs.append(sibling)
        if len(paragraphs) >= MAX_DESC_PARAS:
            break
    return paragraphs

def read_table(start_table):
    tables = []
    current_node = start_table
    while current_node:
        if current_node.name == 'table':
            tables.append(current_node)
        elif current_node.name is not None and current_node.name not in ['p', 'br']:
            break
        current_node = current_node.next_sibling
    
    if not tables: return []
    
    headers = [th.get_text().strip() for th in tables[0].find_all(['th', 'td']) if th.parent == tables[0].tr]
    result = []
    for table in tables:
        for row in table.find_all('tr')[1:]: # Skip header row
            cols = row.find_all('td')
            if not cols: continue
            obj = {}
            for i, col in enumerate(cols):
                if i < len(headers):
                    header_name = headers[i].replace('\n', ' ')
                    obj[header_name] = col.get_text().strip()
            result.append(obj)
    return result

def parse(filename, f):
    doc = BeautifulSoup(f, 'html.parser')
    tables = doc.find_all('table')
    if not tables:
        return None

    table_data = [row for tbl in tables for row in read_table(tbl)]
    names = set()
    extensions = set()

    for inst in table_data:
        # Check various common header names for the instruction name
        instr_raw = next((inst[k] for k in inst if 'Instruction' in k), None)
        if instr_raw:
            for part in instr_raw.split('\n'):
                name = instr_name(part)
                if name: names.add(name)
        
        # Check various common header names for CPUID
        ext = next((inst[k] for k in inst if 'Feature Flag' in k or 'CPUID' in k), None)
        if ext and ext.lower() != 'n/a':
            extensions.add(ext)

    if not names:
        if filename in UNPARSEABLE_INSTR_NAMES:
            for inst in filename.split(":"): names.add(inst)
        else:
            return None

    description_paragraphs = get_description_paragraphs(doc)
    if not description_paragraphs:
        # If no paragraphs found, use the first bit of text after the header as a fallback
        return None

    for para in description_paragraphs:
        for link in para.find_all('a'):
            link['href'] = urllib.parse.urljoin('https://www.felixcloutier.com/x86/', link['href'])
            link['target'] = '_blank'
            link['rel'] = 'noreferrer noopener'

    ext_str = ", ".join(sorted(list(extensions))) if extensions else "base"

    return Instruction(
        filename,
        names,
        description_paragraphs[0].get_text().strip(),
        ''.join(map(str, description_paragraphs)).strip(),
        extension=ext_str
    )

def main():
    args = parser.parse_args()
    if not os.path.isdir(os.path.join(args.inputfolder, 'html')):
        if not os.path.isfile(os.path.join(args.downloadfolder, ARCHIVE_NAME)):
            download_asm_doc_archive(args.downloadfolder)
        extract_asm_doc_archive(args.downloadfolder, args.inputfolder)

    instructions = []
    html_dir = os.path.join(args.inputfolder, 'html')
    for root, _, files in os.walk(html_dir):
        for file in files:
            if file.endswith(".html") and file != 'index.html':
                name = os.path.splitext(file)[0]
                if name in IGNORED_DUPLICATES or name in IGNORED_FILE_NAMES:
                    continue
                with open(os.path.join(root, file), encoding='utf-8') as f:
                    try:
                        instruction = parse(name, f)
                        if instruction:
                            instructions.append(instruction)
                        else:
                            print(f"Skipping {name}: No valid description or table found.")
                    except Exception as e:
                        print(f"Error parsing {name}: {e}")

    instructions.sort(key=lambda b: b.name)
    output_list = []
    for inst in instructions:
        output_list.append({
            "opcodes": sorted(list(inst.names)),
            "extension": inst.extension,
            "tooltip": inst.tooltip,
            "html": inst.body,
            "url": get_url_for_instruction(inst)
        })

    print(f"Writing {len(output_list)} instruction groups to {args.outputpath}")
    with open(args.outputpath, 'w', encoding='utf-8') as f:
        json.dump(output_list, f, indent=4, sort_keys=True)

if __name__ == '__main__':
    main()
