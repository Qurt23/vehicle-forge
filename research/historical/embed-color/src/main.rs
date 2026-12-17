use or_io::container::rpf::{Rpf9Form, Rpf9Sections};
use or_io::gta6::headerless::{embed_texture, key_word, read_dictionary_model};
use std::{env, error::Error, fs, path::Path};

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args().skip(1).collect();
    let [fragment, dictionary, key, output] = args.as_slice() else {
        return Err(
            "usage: embed-color REFERENCE_ZFT DICTIONARY_DIR COLOR_SLOT_KEY OUTPUT_ZFT".into(),
        );
    };
    let key = u64::from_str_radix(key, 16)?;
    let bytes = fs::read(fragment)?;
    if bytes.get(..8) != Some(b"RSC8\x62\x1f\0\0") {
        return Err("expected stored vehicle fragment".into());
    }
    let size =
        |i| -> usize { (u32::from_le_bytes(bytes[i..i + 4].try_into().unwrap()) & !15) as usize };
    if bytes.len() < 16 || 16 + size(8) + size(12) != bytes.len() {
        return Err("invalid fragment extent".into());
    }
    let end = 16 + size(8);
    let mut sections = Rpf9Sections {
        form: Rpf9Form::BlockMapped,
        virtual_section: bytes[16..end].to_vec(),
        physical: bytes[end..].to_vec(),
    };
    let word = key_word(&sections.virtual_section, key)
        .ok_or("fragment contains no matching native texture key")?;
    let dir = Path::new(dictionary);
    let model = read_dictionary_model(
        &fs::read(dir.join("virtual.bin"))?,
        &fs::read(dir.join("physical.bin"))?,
    )?;
    let [texture] = model.textures.as_slice() else {
        return Err("expected one authored texture".into());
    };
    embed_texture(&mut sections, true, key, word, texture)?;
    let mut output_bytes = bytes[..8].to_vec();
    for (section, tag) in [(&sections.virtual_section, 6), (&sections.physical, 2)] {
        let n = u32::try_from(section.len())?;
        if n % 16 != 0 || n >= 1 << 28 {
            return Err("unrepresentable section size".into());
        }
        output_bytes.extend((n | tag).to_le_bytes());
    }
    output_bytes.extend(sections.virtual_section);
    output_bytes.extend(sections.physical);
    use std::io::Write;
    fs::File::create_new(output)?.write_all(&output_bytes)?;
    Ok(())
}
