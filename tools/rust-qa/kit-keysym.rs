    /// Returns the X11 symbol for this character, preferring the first legacy
    /// spelling in the forward table. Unicode noncharacters have no symbol.
    pub fn from_char(ch: char) -> Self {
        let scalar = u32::from(ch);
        let encoded = Self::new(0x0100_0000 + scalar);

        match ch {
            '\x08' => Self::BackSpace,
            '\t' => Self::Tab,
            '\n' => Self::Linefeed,
            '\x0b' => Self::Clear,
            '\r' => Self::Return,
            '\x1b' => Self::Escape,
            '\x7f' => Self::Delete,
            ' '..='~' | '\u{a0}'..='\u{ff}' => Self::new(scalar),
            '\u{fdd0}'..='\u{fdef}' => Self::NoSymbol,
            _ if scalar % 0x1_0000 >= 0xfffe => Self::NoSymbol,
            _ if ch > '\u{ffff}' => encoded,
            _ => KEYSYMTAB
                .iter()
                .find(|entry| u32::from(entry.ucs) == scalar)
                .map_or(encoded, |entry| Self::new(u32::from(entry.keysym))),
        }
    }
