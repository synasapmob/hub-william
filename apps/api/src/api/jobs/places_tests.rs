use super::places::{MAX_PLACE_CHARS, split_places};

fn places(location: &str) -> Vec<String> {
    split_places(location)
}

#[test]
fn a_job_open_in_several_cities_names_each_and_the_country() {
    assert_eq!(
        places(
            "Austin or Chicago or Miami or New York or Old Greenwich or San Francisco or West Palm Beach, United States"
        ),
        [
            "Austin",
            "Chicago",
            "Miami",
            "New York",
            "Old Greenwich",
            "San Francisco",
            "West Palm Beach",
            "United States"
        ]
    );
}

#[test]
fn a_city_with_no_country_takes_the_next_ones_and_each_country_is_a_place_once() {
    assert_eq!(
        places("Geneva or Zug, Switzerland or London, United Kingdom or Paris, France"),
        [
            "Geneva",
            "Zug",
            "London",
            "Paris",
            "Switzerland",
            "United Kingdom",
            "France"
        ]
    );
    assert_eq!(
        places(
            "West Palm Beach or New York or Old Greenwich, United States or London, United Kingdom"
        ),
        [
            "West Palm Beach",
            "New York",
            "Old Greenwich",
            "London",
            "United States",
            "United Kingdom"
        ]
    );
    assert_eq!(
        places("New York, United States or Boston, United States"),
        ["New York", "Boston", "United States"]
    );
}

#[test]
fn a_word_for_or_in_any_case_separates_places() {
    assert_eq!(
        places("Hanoi OR Da Nang Or Hue"),
        ["Hanoi", "Da Nang", "Hue"]
    );
}

#[test]
fn cities_written_in_capitals_are_separate_and_a_state_is_not_a_second_city() {
    assert_eq!(places("HN, HCM"), ["HN", "HCM"]);
    assert_eq!(places("DA NANG, HCM, HN"), ["DA NANG", "HCM", "HN"]);
    assert_eq!(places("Bethesda, MD"), ["Bethesda, MD"]);
    assert_eq!(places("Austin, Texas"), ["Austin, Texas"]);
    assert_eq!(places("HN, Remote"), ["HN, Remote"]);
}

#[test]
fn one_place_stays_as_written_and_nothing_is_no_place() {
    assert_eq!(places("United States"), ["United States"]);
    assert_eq!(places("  Remote \n"), ["Remote"]);
    assert_eq!(places(""), Vec::<String>::new());
    assert_eq!(places("   "), Vec::<String>::new());
    assert_eq!(places("or"), ["or"]);
}

#[test]
fn a_place_is_never_repeated_nor_longer_than_a_filter_value_may_be() {
    assert_eq!(
        places("Chicago or Chicago or Chicago, United States"),
        ["Chicago", "United States"]
    );

    let long = "x".repeat(300);
    for place in places(&format!("{long} or {long}y, {long}z")) {
        assert!(place.chars().count() <= MAX_PLACE_CHARS);
    }
    // a place a job lists is always a value the filter accepts, so picking it can never match nothing
    const { assert!(MAX_PLACE_CHARS <= super::MAX_FILTER_VALUE_CHARS) };
}

#[test]
fn a_job_names_at_most_twelve_places() {
    let many = (0..30)
        .map(|number| format!("City{number}"))
        .collect::<Vec<_>>()
        .join(" or ");

    let found = places(&many);

    assert_eq!(found.len(), 12);
    assert_eq!(found[0], "City0");
}
