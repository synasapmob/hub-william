use axum::{
    Router,
    body::{Body, to_bytes},
    http::{Request, StatusCode},
};
use chrono::{Days, NaiveDate, Utc};
use serde_json::{Value, json};
use sqlx::PgPool;
use tower::ServiceExt;

use crate::{
    api::app,
    core::{AppConfig, AppState, ShopKey},
};

const CRAWLER_KEY: &str = "crawler-key-crawler-key-crawler-key";
const SHOP_KEY: &str = "shop-key-shop-key-shop-key-shop-key";

fn state(pool: PgPool) -> AppState {
    AppState {
        config: AppConfig {
            shop_keys: vec![
                ShopKey {
                    name: "crawler".to_owned(),
                    key: CRAWLER_KEY.as_bytes().to_vec(),
                },
                ShopKey {
                    name: "shopwatcher.org".to_owned(),
                    key: SHOP_KEY.as_bytes().to_vec(),
                },
            ],
            ..AppConfig::default()
        },
        http: reqwest::Client::new(),
        gateway_http: reqwest::Client::new(),
        pool,
    }
}

fn days_ago(days: u64) -> String {
    let today: NaiveDate = Utc::now().date_naive();
    today.checked_sub_days(Days::new(days)).unwrap().to_string()
}

async fn send(router: &Router, request: Request<Body>) -> (StatusCode, Value) {
    let response = router
        .clone()
        .oneshot(request)
        .await
        .expect("router should respond");
    let status = response.status();
    let bytes = to_bytes(response.into_body(), usize::MAX)
        .await
        .expect("body should read");

    (
        status,
        serde_json::from_slice(&bytes).unwrap_or(Value::Null),
    )
}

async fn ingest(router: &Router, key: Option<&str>, body: Value) -> (StatusCode, Value) {
    let mut request = Request::builder()
        .method("POST")
        .uri("/internal/jobs/ingest")
        .header("content-type", "application/json");
    if let Some(key) = key {
        request = request.header("authorization", format!("Bearer {key}"));
    }

    send(
        router,
        request
            .body(Body::from(body.to_string()))
            .expect("request should build"),
    )
    .await
}

async fn read(router: &Router, uri: &str) -> (StatusCode, Value) {
    send(
        router,
        Request::builder()
            .uri(uri)
            .body(Body::empty())
            .expect("request should build"),
    )
    .await
}

fn titles(body: &Value) -> Vec<String> {
    body["items"]
        .as_array()
        .unwrap()
        .iter()
        .map(|job| job["title"].as_str().unwrap().to_owned())
        .collect()
}

fn job(title: &str, url: &str, extra: Value) -> Value {
    let mut job = json!({"title": title, "url": url, "company": "Acme"});
    for (key, value) in extra.as_object().unwrap() {
        job[key] = value.clone();
    }

    job
}

async fn count(pool: &PgPool, table: &str) -> i64 {
    sqlx::query_scalar(&format!("SELECT COUNT(*) FROM {table}"))
        .fetch_one(pool)
        .await
        .unwrap()
}

#[sqlx::test]
async fn what_a_run_read_is_listed_for_anyone_with_its_fields(pool: PgPool) {
    let router = app(state(pool));
    let posted = days_ago(1);

    let (status, summary) = ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "pages": 2, "jobs": [job(
            "Senior Rust Developer", "https://careerviet.vn/job/1",
            json!({"location": "HN", "role": "Backend", "salary": "30 - 40 triệu",
                   "salary_level": "30 - 50 triệu", "salary_amount": 40.0,
                   "experience": "4-5 years", "experience_years": 4.5,
                   "work_model": "Remote", "posted_on": posted}))]}]}),
    )
    .await;
    // reading takes no key
    let (list_status, list) = read(&router, "/jobs").await;

    assert_eq!(status, StatusCode::OK);
    assert_eq!(summary, json!({"sources": 1, "written": 1, "skipped": 0}));
    assert_eq!(list_status, StatusCode::OK);
    assert_eq!(
        (
            list["total"].clone(),
            list["page"].clone(),
            list["page_size"].clone()
        ),
        (json!(1), json!(1), json!(50))
    );
    let listed = &list["items"][0];
    assert_eq!(listed["title"], "Senior Rust Developer");
    assert_eq!(listed["url"], "https://careerviet.vn/job/1");
    assert_eq!(listed["source"], "careerviet");
    assert_eq!(listed["role"], "Backend");
    assert_eq!(listed["location"], "HN");
    assert_eq!(listed["work_model"], "Remote");
    assert_eq!(listed["salary_level"], "30 - 50 triệu");
    assert_eq!(listed["experience"], "4-5 years");
    assert_eq!(listed["posted_on"], posted);
    assert!(listed["first_seen_at"].is_string());
}

#[sqlx::test]
async fn the_same_job_sent_again_is_updated_and_not_added(pool: PgPool) {
    let router = app(state(pool.clone()));
    let run = |salary: &str| {
        json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [job(
            "React Dev", "https://jobfound.org/job/1", json!({"salary": salary, "posted_on": days_ago(2)}))]}]})
    };

    ingest(&router, Some(CRAWLER_KEY), run("$100K")).await;
    sqlx::query("UPDATE job_listings SET last_seen_at = NOW() - INTERVAL '3 hours'")
        .execute(&pool)
        .await
        .unwrap();
    ingest(&router, Some(CRAWLER_KEY), run("$120K")).await;

    assert_eq!(count(&pool, "job_listings").await, 1);
    let (_, list) = read(&router, "/jobs").await;
    assert_eq!(list["items"][0]["salary"], "$120K");
    let recent: bool = sqlx::query_scalar(
        "SELECT last_seen_at > NOW() - INTERVAL '1 minute' AND first_seen_at < last_seen_at FROM job_listings",
    )
    .fetch_one(&pool)
    .await
    .unwrap();
    assert!(recent, "seen again now, first seen earlier");
}

#[sqlx::test]
async fn a_later_run_that_shows_no_date_keeps_the_date_it_had(pool: PgPool) {
    let router = app(state(pool));
    let body = |extra: Value| json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [job("Dev", "https://jobfound.org/job/1", extra)]}]});

    ingest(
        &router,
        Some(CRAWLER_KEY),
        body(json!({"posted_on": days_ago(3)})),
    )
    .await;
    ingest(&router, Some(CRAWLER_KEY), body(json!({}))).await;

    let (_, list) = read(&router, "/jobs").await;
    assert_eq!(list["items"][0]["posted_on"], days_ago(3));
}

#[sqlx::test]
async fn two_jobs_on_one_page_with_different_titles_are_both_kept(pool: PgPool) {
    let router = app(state(pool));

    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "topicus", "status": "ok", "jobs": [
            job("Developer", "https://topicus.example/careers", json!({})),
            job("Designer", "https://topicus.example/careers", json!({}))]}]}),
    )
    .await;

    let (_, list) = read(&router, "/jobs?sort=title").await;
    assert_eq!(titles(&list), ["Designer", "Developer"]);
}

#[sqlx::test]
async fn only_the_crawlers_key_may_write_and_a_refused_request_writes_nothing(pool: PgPool) {
    let router = app(state(pool.clone()));
    let body = json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [job("Dev", "https://careerviet.vn/job/1", json!({}))]}]});

    let none = ingest(&router, None, body.clone()).await;
    let unknown = ingest(
        &router,
        Some("nobody-nobody-nobody-nobody-nobody-0"),
        body.clone(),
    )
    .await;
    let shop = ingest(&router, Some(SHOP_KEY), body).await;

    for (status, _) in [none, unknown, shop] {
        assert_eq!(status, StatusCode::FORBIDDEN);
    }
    assert_eq!(count(&pool, "job_listings").await, 0);
    assert_eq!(count(&pool, "job_source_runs").await, 0);
}

#[sqlx::test]
async fn a_request_that_is_wrong_as_a_whole_stores_none_of_it(pool: PgPool) {
    let router = app(state(pool.clone()));

    let (status, _) = ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [
            {"source": "careerviet", "status": "ok", "jobs": [job("Dev", "https://careerviet.vn/job/1", json!({}))]},
            {"source": "Careerviet", "status": "ok"}]}),
    )
    .await;

    assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
    assert_eq!(count(&pool, "job_listings").await, 0);
}

#[sqlx::test]
async fn a_blocked_source_is_shown_with_its_status_and_the_time_it_last_worked(pool: PgPool) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [job("Dev", "https://careerviet.vn/job/1", json!({}))]}]}),
    )
    .await;
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [
            {"source": "careerviet", "status": "blocked", "message": "the site blocked this browser"},
            {"source": "jobfound", "status": "empty", "message": "no job cards appeared"}]}),
    )
    .await;

    let (status, filters) = read(&router, "/jobs/filters").await;

    assert_eq!(status, StatusCode::OK);
    let sources = filters["sources"].as_array().unwrap();
    let source = |name: &str| {
        sources
            .iter()
            .find(|source| source["source"] == name)
            .unwrap()
    };
    assert_eq!(source("careerviet")["status"], "blocked");
    assert_eq!(
        source("careerviet")["message"],
        "the site blocked this browser"
    );
    assert_eq!(
        source("careerviet")["jobs"],
        1,
        "what it had is still listed"
    );
    assert!(
        source("careerviet")["last_ok_at"].is_string(),
        "and when it last worked is kept"
    );
    assert_eq!(source("jobfound")["status"], "empty");
    assert_eq!(source("jobfound")["jobs"], 0);
    assert!(source("jobfound")["last_ok_at"].is_null());
    assert!(filters["updated_at"].is_string());
}

#[sqlx::test]
async fn a_job_no_run_has_read_for_two_days_is_no_longer_listed(pool: PgPool) {
    let router = app(state(pool.clone()));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [
            job("Still open", "https://careerviet.vn/job/1", json!({})),
            job("Taken down", "https://careerviet.vn/job/2", json!({}))]}]}),
    )
    .await;
    sqlx::query("UPDATE job_listings SET last_seen_at = NOW() - INTERVAL '49 hours' WHERE title = 'Taken down'")
        .execute(&pool)
        .await
        .unwrap();

    let (_, list) = read(&router, "/jobs").await;
    let (_, filters) = read(&router, "/jobs/filters").await;

    assert_eq!(titles(&list), ["Still open"]);
    assert_eq!(list["total"], 1);
    assert_eq!(filters["sources"][0]["jobs"], 1);
}

#[sqlx::test]
async fn filters_combine_and_a_place_with_a_comma_survives(pool: PgPool) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [
            {"source": "careerviet", "status": "ok", "jobs": [
                job("Frontend A", "https://careerviet.vn/1", json!({"role": "Frontend", "location": "HN"})),
                job("Backend B", "https://careerviet.vn/2", json!({"role": "Backend", "location": "HCM"}))]},
            {"source": "jobfound", "status": "ok", "jobs": [
                job("Frontend C", "https://jobfound.org/job/3", json!({"role": "Frontend", "location": "Bethesda, MD", "work_model": "Hybrid"})),
                job("Backend D", "https://jobfound.org/job/4", json!({"role": "Backend", "location": "United States", "work_model": "Remote"}))]}]}),
    )
    .await;
    let found = |uri: &'static str| {
        let router = router.clone();
        async move { titles(&read(&router, uri).await.1) }
    };
    let sorted = |mut titles: Vec<String>| {
        titles.sort();
        titles
    };

    assert_eq!(
        sorted(found("/jobs?source=jobfound").await),
        ["Backend D", "Frontend C"]
    );
    assert_eq!(
        sorted(found("/jobs?role=Frontend").await),
        ["Frontend A", "Frontend C"]
    );
    assert_eq!(
        found("/jobs?role=Frontend&source=jobfound").await,
        ["Frontend C"]
    );
    assert_eq!(
        sorted(found("/jobs?location=HN%7CHCM").await),
        ["Backend B", "Frontend A"]
    );
    assert_eq!(
        found("/jobs?location=Bethesda%2C%20MD").await,
        ["Frontend C"]
    );
    assert_eq!(
        sorted(found("/jobs?work_model=Remote%7CHybrid").await),
        ["Backend D", "Frontend C"]
    );
    assert_eq!(found("/jobs?source=nowhere").await, Vec::<String>::new());
}

#[sqlx::test]
async fn a_job_open_in_several_places_is_listed_under_each_one_by_one(pool: PgPool) {
    let router = app(state(pool));
    let sentence = "Austin or Chicago or New York, United States";
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [
            job("Several cities", "https://jobfound.org/job/1", json!({"location": sentence})),
            job("Chicago only", "https://jobfound.org/job/2", json!({"location": "Chicago"})),
            job("Two cities", "https://careerviet.vn/job/3", json!({"location": "HN, HCM"})),
            job("A state", "https://jobfound.org/job/4", json!({"location": "Bethesda, MD"}))]}]}),
    )
    .await;
    let found = |uri: &'static str| {
        let router = router.clone();
        async move {
            let mut titles = titles(&read(&router, uri).await.1);
            titles.sort();
            titles
        }
    };

    let (_, filters) = read(&router, "/jobs/filters").await;

    let places = filters["locations"]
        .as_array()
        .unwrap()
        .iter()
        .map(|place| {
            (
                place["value"].as_str().unwrap().to_owned(),
                place["count"].as_i64().unwrap(),
            )
        })
        .collect::<Vec<_>>();
    assert!(
        places.contains(&("Chicago".to_owned(), 2)),
        "a job in three cities counts in each: {places:?}"
    );
    assert!(places.contains(&("Austin".to_owned(), 1)));
    assert!(places.contains(&("United States".to_owned(), 1)));
    assert!(places.contains(&("HN".to_owned(), 1)) && places.contains(&("HCM".to_owned(), 1)));
    assert!(
        places.contains(&("Bethesda, MD".to_owned(), 1)),
        "a state is not a second city"
    );
    assert!(
        places
            .iter()
            .all(|(place, _)| place != sentence && place.chars().count() <= 80),
        "the whole sentence is not a place: {places:?}"
    );

    assert_eq!(
        found("/jobs?location=Chicago").await,
        ["Chicago only", "Several cities"]
    );
    assert_eq!(found("/jobs?location=Austin").await, ["Several cities"]);
    assert_eq!(
        found("/jobs?location=United%20States").await,
        ["Several cities"]
    );
    assert_eq!(found("/jobs?location=HCM").await, ["Two cities"]);
    assert_eq!(
        found("/jobs?location=HN%7CAustin").await,
        ["Several cities", "Two cities"]
    );
    assert_eq!(found("/jobs?location=Bethesda%2C%20MD").await, ["A state"]);
    // the sentence itself still shows in the list
    let (_, list) = read(&router, "/jobs?location=Austin").await;
    assert_eq!(list["items"][0]["location"], sentence);
}

#[sqlx::test]
async fn a_filter_value_that_is_too_long_is_a_refusal_and_not_an_empty_list(pool: PgPool) {
    let router = app(state(pool));

    let (status, body) = read(&router, &format!("/jobs?location={}", "x".repeat(101))).await;

    assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
    assert_eq!(body["message"], "A filter value is at most 100 characters.");
}

#[sqlx::test]
async fn a_search_finds_a_title_or_a_company_and_treats_a_percent_as_text(pool: PgPool) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [
            job("React Native Engineer", "https://careerviet.vn/1", json!({"company": "Globex"})),
            job("Data Analyst", "https://careerviet.vn/2", json!({"company": "Initech React"})),
            job("Support 100% remote", "https://careerviet.vn/3", json!({"company": "Hooli"})),
            job("Support 1000 remote", "https://careerviet.vn/4", json!({"company": "Hooli"}))]}]}),
    )
    .await;

    let (_, by_word) = read(&router, "/jobs?q=REACT&sort=title").await;
    let (_, by_percent) = read(&router, "/jobs?q=100%25").await;

    assert_eq!(titles(&by_word), ["Data Analyst", "React Native Engineer"]);
    assert_eq!(titles(&by_percent), ["Support 100% remote"]);
}

#[sqlx::test]
async fn days_keeps_a_job_with_no_date_and_drops_an_old_one_unless_every_date_is_asked_for(
    pool: PgPool,
) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [
            job("This week", "https://careerviet.vn/1", json!({"posted_on": days_ago(3)})),
            job("Last quarter", "https://careerviet.vn/2", json!({"posted_on": days_ago(90)})),
            job("No date", "https://careerviet.vn/3", json!({}))]}]}),
    )
    .await;

    let (_, default) = read(&router, "/jobs?sort=title").await;
    let (_, week) = read(&router, "/jobs?days=7&sort=title").await;
    let (_, every) = read(&router, "/jobs?days=0&sort=title").await;

    assert_eq!(titles(&default), ["No date", "This week"]);
    assert_eq!(titles(&week), ["No date", "This week"]);
    assert_eq!(titles(&every), ["Last quarter", "No date", "This week"]);
}

#[sqlx::test]
async fn sorting_puts_a_job_with_nothing_to_sort_by_last_whichever_way_it_runs(pool: PgPool) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [
            job("Mid", "https://careerviet.vn/1", json!({"salary_amount": 20.0, "experience_years": 3.0, "posted_on": days_ago(5)})),
            job("High", "https://careerviet.vn/2", json!({"salary_amount": 60.0, "experience_years": 5.25, "posted_on": days_ago(1)})),
            job("Negotiable", "https://careerviet.vn/3", json!({"salary_amount": -1.0, "experience_years": 0.0, "posted_on": days_ago(9)})),
            job("Nothing", "https://careerviet.vn/4", json!({}))]}]}),
    )
    .await;
    let order = |uri: &'static str| {
        let router = router.clone();
        async move { titles(&read(&router, uri).await.1) }
    };

    assert_eq!(
        order("/jobs?sort=salary").await,
        ["High", "Mid", "Negotiable", "Nothing"]
    );
    assert_eq!(
        order("/jobs?sort=salary&order=asc").await,
        ["Negotiable", "Mid", "High", "Nothing"]
    );
    assert_eq!(
        order("/jobs?sort=experience").await,
        ["High", "Mid", "Negotiable", "Nothing"]
    );
    assert_eq!(
        order("/jobs?sort=posted").await,
        ["High", "Mid", "Negotiable", "Nothing"]
    );
    assert_eq!(
        order("/jobs?sort=posted&order=asc").await,
        ["Negotiable", "Mid", "High", "Nothing"]
    );
    assert_eq!(
        order("/jobs?sort=title&order=desc").await,
        ["Nothing", "Negotiable", "Mid", "High"]
    );
}

#[sqlx::test]
async fn pages_do_not_repeat_or_skip_a_job_and_report_the_whole_count(pool: PgPool) {
    let router = app(state(pool));
    let jobs = (1..=5)
        .map(|number| {
            job(
                &format!("Dev {number}"),
                &format!("https://careerviet.vn/{number}"),
                json!({"salary_amount": f64::from(number)}),
            )
        })
        .collect::<Vec<_>>();
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": jobs}]}),
    )
    .await;

    let (_, first) = read(&router, "/jobs?sort=salary&page_size=2&page=1").await;
    let (_, second) = read(&router, "/jobs?sort=salary&page_size=2&page=2").await;
    let (_, last) = read(&router, "/jobs?sort=salary&page_size=2&page=3").await;
    let (_, beyond) = read(&router, "/jobs?sort=salary&page_size=2&page=4").await;

    assert_eq!(titles(&first), ["Dev 5", "Dev 4"]);
    assert_eq!(titles(&second), ["Dev 3", "Dev 2"]);
    assert_eq!(titles(&last), ["Dev 1"]);
    assert_eq!(titles(&beyond), Vec::<String>::new());
    for page in [&first, &second, &last, &beyond] {
        assert_eq!(page["total"], 5);
    }
}

#[sqlx::test]
async fn the_filter_lists_count_the_listed_jobs_most_common_first(pool: PgPool) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "careerviet", "status": "ok", "jobs": [
            job("A", "https://careerviet.vn/1", json!({"role": "Backend", "location": "HN", "salary_level": "10 - 20 triệu"})),
            job("B", "https://careerviet.vn/2", json!({"role": "Backend", "location": "HN", "salary_level": "10 - 20 triệu", "work_model": "Remote"})),
            job("C", "https://careerviet.vn/3", json!({"role": "Frontend", "location": "HCM"})),
            job("D", "https://careerviet.vn/4", json!({}))]}]}),
    )
    .await;

    let (_, filters) = read(&router, "/jobs/filters").await;

    assert_eq!(
        filters["roles"],
        json!([{"value": "Backend", "count": 2}, {"value": "Frontend", "count": 1}])
    );
    assert_eq!(
        filters["locations"],
        json!([{"value": "HN", "count": 2}, {"value": "HCM", "count": 1}])
    );
    assert_eq!(
        filters["work_models"],
        json!([{"value": "Remote", "count": 1}])
    );
    assert_eq!(
        filters["salary_levels"],
        json!([{"value": "10 - 20 triệu", "count": 2}])
    );
}

#[sqlx::test]
async fn a_sort_that_is_not_listed_is_a_bad_request(pool: PgPool) {
    let router = app(state(pool));

    let (status, _) = read(&router, "/jobs?sort=url").await;

    assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
}
