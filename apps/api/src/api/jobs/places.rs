//! The places a job lists. A site writes them as one text, `HN, HCM` for a job in two
//! cities or `Austin or Chicago, United States` for one that is open in several, and a
//! filter needs them one by one: a person picks `Chicago`, not a sentence.

use super::clean;

/// A place is at most this long, so it is always a value a filter accepts.
pub(super) const MAX_PLACE_CHARS: usize = 80;
/// A job names at most this many places; the rest is a text a site wrote without end.
const MAX_PLACES: usize = 12;
const OR: &str = " or ";

/// The places a location text names, each once, in the order the text gives them.
///
/// - `A or B, Country or C` is three places and the country: a city with no country
///   takes the next one's, and the countries are places of their own, so `Switzerland`
///   finds Geneva and Zug.
/// - `HN, HCM` is two places, because every piece is written in capitals. `Bethesda, MD`
///   and `Austin, Texas` are one place each: a comma there is a state, not a second city.
/// - Anything else is one place, as written.
pub(super) fn split_places(location: &str) -> Vec<String> {
    let whole = clean(location, 300);
    if whole.is_empty() {
        return Vec::new();
    }

    let lowered = whole.to_ascii_lowercase();
    let mut parts = Vec::new();
    let mut start = 0;
    while let Some(found) = lowered[start..].find(OR) {
        parts.push(&whole[start..start + found]);
        start += found + OR.len();
    }
    parts.push(&whole[start..]);

    let mut places: Vec<String> = Vec::new();
    if parts.len() > 1 {
        let mut regions = Vec::new();
        for part in parts {
            match part.rsplit_once(',') {
                Some((city, region)) => {
                    places.push(city.to_owned());
                    regions.push(region.to_owned());
                }
                None => places.push(part.to_owned()),
            }
        }
        places.extend(regions);
    } else if whole.contains(',') && whole.split(',').all(in_capitals) {
        places.extend(whole.split(',').map(str::to_owned));
    } else {
        places.push(whole);
    }

    let mut kept: Vec<String> = Vec::new();
    for place in places {
        let place = clean(&place, MAX_PLACE_CHARS);
        if !place.is_empty() && !kept.contains(&place) {
            kept.push(place);
        }
    }
    kept.truncate(MAX_PLACES);

    kept
}

/// `HN`, `DA NANG`: letters and spaces, all in capitals.
fn in_capitals(piece: &str) -> bool {
    let piece = piece.trim();

    !piece.is_empty()
        && piece
            .chars()
            .all(|character| character.is_ascii_uppercase() || character == ' ')
}
