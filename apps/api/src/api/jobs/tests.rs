use std::collections::BTreeMap;

use chrono::NaiveDate;
use serde_json::{Value, json};

use super::{
    DEFAULT_DAYS, JobFilter, JobListQuery, JobSort, MAX_FILTER_VALUE_CHARS, clean, escape_like,
    import::{ImportRequest, normalize_import},
    ingest::{IngestRequest, MAX_PLACE_CHARS, NormalizedJob, NormalizedRun, normalize},
};
use crate::core::ApiError;

fn day(year: i32, month: u32, date: u32) -> NaiveDate {
    NaiveDate::from_ymd_opt(year, month, date).unwrap()
}

fn filter(build: impl FnOnce(&mut JobListQuery)) -> Result<JobFilter, ApiError> {
    let mut query = JobListQuery::default();
    build(&mut query);

    JobFilter::from_query(query)
}

fn runs(body: Value, today: NaiveDate) -> Result<(Vec<NormalizedRun>, usize), ApiError> {
    normalize(
        serde_json::from_value::<IngestRequest>(body).unwrap(),
        today,
    )
}

fn is_invalid<T>(result: &Result<T, ApiError>) -> bool {
    matches!(result, Err(ApiError::Validation(_)))
}

#[test]
fn a_list_with_no_query_is_the_newest_month_in_pages_of_fifty() {
    let filter = filter(|_| {}).unwrap();

    assert_eq!(filter.sort, JobSort::Posted);
    assert!(filter.descending);
    assert_eq!(filter.days, Some(DEFAULT_DAYS));
    assert_eq!((filter.page, filter.page_size), (1, 50));
    assert_eq!(filter.text, None);
    assert!(filter.sources.is_empty() && filter.roles.is_empty() && filter.locations.is_empty());
}

#[test]
fn a_date_an_amount_and_years_read_from_the_greatest_and_a_name_from_a() {
    for (sort, descending) in [
        ("posted", true),
        ("salary", true),
        ("experience", true),
        ("company", false),
        ("title", false),
    ] {
        let filter = filter(|query| query.sort = Some(sort.to_owned())).unwrap();
        assert_eq!(filter.descending, descending, "{sort}");
    }

    let reversed = filter(|query| {
        query.sort = Some("company".to_owned());
        query.order = Some("desc".to_owned());
    })
    .unwrap();
    assert!(reversed.descending);
}

#[test]
fn a_sort_or_order_that_is_not_listed_is_refused_and_never_reaches_the_query() {
    assert!(is_invalid(&filter(|query| {
        query.sort = Some("salary_amount; DROP TABLE job_listings".to_owned())
    })));
    assert!(is_invalid(&filter(|query| {
        query.order = Some("sideways".to_owned())
    })));
}

#[test]
fn a_page_and_its_size_stay_in_range() {
    let paged = |page: i64, page_size: i64| {
        let filter = filter(|query| {
            query.page = Some(page);
            query.page_size = Some(page_size);
        })
        .unwrap();
        (filter.page, filter.page_size)
    };

    assert_eq!(paged(0, 0), (1, 1));
    assert_eq!(paged(-4, 500), (1, 100));
    assert_eq!(paged(7, 25), (7, 25));
}

#[test]
fn days_leaves_out_nothing_at_zero_and_is_capped_at_a_year() {
    let days = |days: i64| filter(|query| query.days = Some(days)).unwrap().days;

    assert_eq!(days(0), None);
    assert_eq!(days(-3), None);
    assert_eq!(days(7), Some(7));
    assert_eq!(days(100_000), Some(365));
}

#[test]
fn a_list_is_split_on_a_bar_so_a_place_may_hold_a_comma() {
    let filter = filter(|query| {
        query.location = Some(" Bethesda,  MD |HN| |HN|HCM ".to_owned());
        query.source = Some("careerviet|jobfound".to_owned());
    })
    .unwrap();

    assert_eq!(filter.locations, ["Bethesda, MD", "HN", "HCM"]);
    assert_eq!(filter.sources, ["careerviet", "jobfound"]);
}

#[test]
fn a_filter_value_that_is_too_long_is_refused_and_not_cut() {
    // cut to 100 characters it would match no job and say nothing
    let long = "x".repeat(101);

    assert!(is_invalid(&filter(|query| {
        query.location = Some(format!("HN|{long}"))
    })));
    assert!(filter(|query| query.location = Some("x".repeat(100))).is_ok());
}

#[test]
fn a_filter_with_too_many_values_is_refused() {
    let many = (0..21).map(|number| number.to_string()).collect::<Vec<_>>();

    assert!(is_invalid(&filter(|query| {
        query.role = Some(many.join("|"))
    })));
}

#[test]
fn a_search_is_squeezed_and_cut_and_a_blank_one_is_no_search() {
    assert_eq!(
        filter(|query| query.q = Some("  react \n  native ".to_owned()))
            .unwrap()
            .text
            .as_deref(),
        Some("react native")
    );
    assert_eq!(
        filter(|query| query.q = Some("   ".to_owned()))
            .unwrap()
            .text,
        None
    );
    assert_eq!(clean(&"x".repeat(500), 100).chars().count(), 100);
}

#[test]
fn a_percent_or_underscore_in_a_search_is_text_and_not_a_wildcard() {
    assert_eq!(escape_like("100% _done_"), "100\\% \\_done\\_");
    assert_eq!(escape_like("a\\b"), "a\\\\b");
    assert_eq!(escape_like("plain"), "plain");
}

#[test]
fn a_run_is_cleaned_and_a_job_that_cannot_be_used_is_counted_and_left_out() {
    let (runs, skipped) = runs(
        json!({"runs": [{
            "source": "careerviet", "status": "ok", "message": "  stopped\n after 2 pages ", "pages": 2,
            "jobs": [
                {"title": "  Senior   Rust Dev ", "url": " https://careerviet.vn/job/1 ", "company": "Acme",
                 "location": "HN", "salary": "10 - 15 triệu", "salary_level": "10 - 20 triệu",
                 "salary_amount": 15.0, "experience": "2-4 years", "experience_years": 3.0,
                 "role": "Backend", "posted_on": "2026-11-29"},
                {"title": "No address", "url": ""},
                {"title": "Plain http", "url": "http://careerviet.vn/job/2"},
                {"title": "A space", "url": "https://careerviet.vn/job 3"},
                {"title": "   ", "url": "https://careerviet.vn/job/4"},
                {"title": "Senior Rust Dev", "url": "https://careerviet.vn/job/1"},
            ]
        }]}),
        day(2026, 12, 1),
    )
    .unwrap();

    // no address, plain http, a space in the address, a blank title, and the first job again
    assert_eq!(skipped, 5);
    let run = &runs[0];
    assert_eq!(
        (run.source.as_str(), run.status.as_str(), run.pages),
        ("careerviet", "ok", 2)
    );
    assert_eq!(run.message, "stopped after 2 pages");
    assert_eq!(run.jobs.len(), 1);
    let job = &run.jobs[0];
    assert_eq!(job.title, "Senior Rust Dev");
    assert_eq!(job.url, "https://careerviet.vn/job/1");
    assert_eq!(job.salary_amount, Some(15.0));
    assert_eq!(job.posted_on, Some(day(2026, 11, 29)));
}

#[test]
fn two_jobs_that_share_a_page_but_not_a_title_are_two_jobs() {
    // Topicus's career page points every title at one address.
    let (runs, skipped) = runs(
        json!({"runs": [{"source": "topicus", "status": "ok", "jobs": [
            {"title": "Developer", "url": "https://topicus.example/careers"},
            {"title": "Designer", "url": "https://topicus.example/careers"},
            {"title": "Developer", "url": "https://topicus.example/careers"},
        ]}]}),
        day(2026, 12, 1),
    )
    .unwrap();

    assert_eq!((runs[0].jobs.len(), skipped), (2, 1));
}

#[test]
fn a_posting_date_a_site_could_not_have_written_is_dropped_and_the_job_kept() {
    let (runs, skipped) = runs(
        json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [
            {"title": "Tomorrow", "url": "https://jobfound.org/job/a", "posted_on": "2026-12-02"},
            {"title": "In two days", "url": "https://jobfound.org/job/b", "posted_on": "2026-12-03"},
            {"title": "Ancient", "url": "https://jobfound.org/job/c", "posted_on": "1999-12-31"},
            {"title": "No date", "url": "https://jobfound.org/job/d"},
        ]}]}),
        day(2026, 12, 1),
    )
    .unwrap();

    let dates = runs[0]
        .jobs
        .iter()
        .map(|job| job.posted_on)
        .collect::<Vec<_>>();
    assert_eq!(skipped, 0);
    assert_eq!(dates, [Some(day(2026, 12, 2)), None, None, None]);
}

#[test]
fn a_blocked_source_sends_its_status_and_no_jobs() {
    let (runs, skipped) = runs(
        json!({"runs": [{"source": "topcv", "status": "blocked", "message": "the site blocked this browser"}]}),
        day(2026, 12, 1),
    )
    .unwrap();

    assert_eq!(skipped, 0);
    assert_eq!(
        (runs[0].status.as_str(), runs[0].jobs.len(), runs[0].pages),
        ("blocked", 0, 0)
    );
}

#[test]
fn a_request_that_is_wrong_as_a_whole_is_refused() {
    let today = day(2026, 12, 1);
    let one = |source: &str, status: &str| json!({"source": source, "status": status});

    assert!(is_invalid(&runs(json!({"runs": []}), today)));
    assert!(is_invalid(&runs(
        json!({"runs": (0..21).map(|number| one(&format!("s{number}"), "ok")).collect::<Vec<_>>()}),
        today
    )));
    assert!(is_invalid(&runs(
        json!({"runs": [one("Careerviet", "ok")]}),
        today
    )));
    assert!(is_invalid(&runs(
        json!({"runs": [one("career viet", "ok")]}),
        today
    )));
    assert!(is_invalid(&runs(json!({"runs": [one("", "ok")]}), today)));
    assert!(is_invalid(&runs(
        json!({"runs": [one("careerviet", "OK")]}),
        today
    )));
    assert!(is_invalid(&runs(
        json!({"runs": [one("careerviet", "")]}),
        today
    )));
    assert!(is_invalid(&runs(
        json!({"runs": [one("careerviet", "ok"), one("careerviet", "blocked")]}),
        today
    )));
}

#[test]
fn a_request_with_more_than_ten_thousand_jobs_is_refused() {
    let jobs = (0..10_001)
        .map(|number| json!({"title": "Dev", "url": format!("https://example.test/{number}")}))
        .collect::<Vec<_>>();

    assert!(is_invalid(&runs(
        json!({"runs": [{"source": "big", "status": "ok", "jobs": jobs}]}),
        day(2026, 12, 1)
    )));
}

#[test]
fn the_groups_a_job_is_in_are_kept_as_sent_cleaned_and_once_each() {
    let (runs, _) = runs(
        json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [
            {"title": "Dev", "url": "https://jobfound.org/job/a", "location": "Austin or Chicago, United States",
             "places": ["United States", "  HN ", "United States", "", "Europe"]},
            {"title": "Old tool", "url": "https://jobfound.org/job/b", "location": "Austin"},
        ]}]}),
        day(2026, 12, 1),
    )
    .unwrap();

    assert_eq!(runs[0].jobs[0].places, ["United States", "HN", "Europe"]);
    assert_eq!(runs[0].jobs[0].location, "Austin or Chicago, United States");
    assert!(
        runs[0].jobs[1].places.is_empty(),
        "a job sent without groups is in none"
    );
}

#[test]
fn a_group_is_cut_to_what_a_filter_accepts_and_a_job_is_in_at_most_twelve() {
    // a group the crawler could never make, but the API does not trust what it is sent
    let long = "x".repeat(300);
    let many = (0..30)
        .map(|number| format!("Group {number}"))
        .collect::<Vec<_>>();
    let (runs, _) = runs(
        json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [
            {"title": "Long", "url": "https://jobfound.org/job/a", "places": [long]},
            {"title": "Many", "url": "https://jobfound.org/job/b", "places": many},
        ]}]}),
        day(2026, 12, 1),
    )
    .unwrap();

    assert_eq!(runs[0].jobs[0].places[0].chars().count(), MAX_PLACE_CHARS);
    assert_eq!(runs[0].jobs[1].places.len(), 12);
    // picking a group the API keeps can never be refused by the filter as too long
    const { assert!(MAX_PLACE_CHARS <= MAX_FILTER_VALUE_CHARS) };
}

fn import(body: Value) -> Result<(BTreeMap<String, Vec<NormalizedJob>>, usize), ApiError> {
    normalize_import(
        serde_json::from_value::<ImportRequest>(body).unwrap(),
        day(2026, 12, 2),
    )
}

#[test]
fn an_import_is_grouped_by_source_and_a_row_that_cannot_be_used_is_counted_and_left_out() {
    let (sources, skipped) = import(json!({"jobs": [
        {"source": "itviec", "title": "  Rust   Developer ", "url": "https://itviec.com/a", "company": "Acme"},
        {"source": "itviec", "title": "Go Developer", "url": "https://itviec.com/b"},
        {"source": "topcv", "title": "PHP Developer", "url": "https://topcv.vn/c"},
        // no source, a source that is not a word, no title, no https address
        {"title": "No source", "url": "https://itviec.com/d"},
        {"source": "ITviec", "title": "Upper case source", "url": "https://itviec.com/e"},
        {"source": "itviec", "title": "", "url": "https://itviec.com/f"},
        {"source": "itviec", "title": "Plain http", "url": "http://itviec.com/g"},
    ]}))
    .unwrap();

    assert_eq!(skipped, 4);
    assert_eq!(sources.keys().collect::<Vec<_>>(), ["itviec", "topcv"]);
    assert_eq!(sources["itviec"][0].title, "Rust Developer");
    assert_eq!(sources["itviec"].len(), 2);
    assert_eq!(sources["topcv"].len(), 1);
}

#[test]
fn the_same_job_twice_in_a_file_is_one_job_and_one_skipped_row() {
    let (sources, skipped) = import(json!({"jobs": [
        {"source": "itviec", "title": "Rust Developer", "url": "https://itviec.com/a"},
        {"source": "itviec", "title": "Rust Developer", "url": "https://itviec.com/a"},
        // the same address with another title is another job, as Topicus needs
        {"source": "itviec", "title": "Go Developer", "url": "https://itviec.com/a"},
    ]}))
    .unwrap();

    assert_eq!((sources["itviec"].len(), skipped), (2, 1));
}

#[test]
fn a_jobs_json_of_the_tool_is_accepted_with_the_fields_the_api_does_not_keep() {
    let (sources, skipped) = import(json!({"jobs": [{
        "source": "careerviet", "role": "Backend", "title": "Senior Rust Developer", "company": "Acme",
        "location": "Hà Nội", "places": ["HN"], "work_model": "", "salary": "30 - 40 triệu",
        "salary_level": "30 - 50 triệu", "salary_amount": 40.0, "experience": "4-5 years",
        "experience_years": 4.5, "posted_on": "2026-11-29", "tags": ["Rust", "Axum"],
        "url": "https://careerviet.vn/job/1", "scraped_at": "2026-12-02T10:00:00",
    }]}))
    .unwrap();

    let job = &sources["careerviet"][0];
    assert_eq!(skipped, 0);
    assert_eq!(
        (
            job.role.as_str(),
            job.places.clone(),
            job.salary_amount,
            job.posted_on
        ),
        (
            "Backend",
            vec!["HN".to_owned()],
            Some(40.0),
            Some(day(2026, 11, 29))
        )
    );
}

#[test]
fn an_import_of_nothing_or_of_too_many_jobs_is_refused() {
    assert!(is_invalid(&import(json!({"jobs": []}))));

    let many =
        vec![json!({"source": "itviec", "title": "A", "url": "https://itviec.com/a"}); 10_001];
    assert!(is_invalid(&import(json!({ "jobs": many }))));
}
