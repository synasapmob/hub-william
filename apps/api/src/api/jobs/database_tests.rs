use axum::{
    Json, Router,
    body::{Body, to_bytes},
    extract::State,
    http::{Request, StatusCode},
};
use axum_extra::extract::CookieJar;
use chrono::{Days, NaiveDate, Utc};
use serde_json::{Value, json};
use sqlx::PgPool;
use tower::ServiceExt;

use crate::{
    api::{
        app,
        auth::{RegisterRequest, register},
    },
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
            json!({"location": "HN", "places": ["HN"], "role": "Backend", "salary": "30 - 40 triệu",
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
async fn filters_combine_and_a_location_filter_takes_several_groups(pool: PgPool) {
    let router = app(state(pool));
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [
            {"source": "careerviet", "status": "ok", "jobs": [
                job("Frontend A", "https://careerviet.vn/1", json!({"role": "Frontend", "location": "HN", "places": ["HN"]})),
                job("Backend B", "https://careerviet.vn/2", json!({"role": "Backend", "location": "HCM", "places": ["HCM"]}))]},
            {"source": "jobfound", "status": "ok", "jobs": [
                job("Frontend C", "https://jobfound.org/job/3", json!({"role": "Frontend", "location": "Bethesda, MD", "places": ["United States"], "work_model": "Hybrid"})),
                job("Backend D", "https://jobfound.org/job/4", json!({"role": "Backend", "location": "United States", "places": ["United States"], "work_model": "Remote"}))]}]}),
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
        sorted(found("/jobs?location=United%20States").await),
        ["Backend D", "Frontend C"]
    );
    assert_eq!(
        sorted(found("/jobs?work_model=Remote%7CHybrid").await),
        ["Backend D", "Frontend C"]
    );
    assert_eq!(found("/jobs?source=nowhere").await, Vec::<String>::new());
}

#[sqlx::test]
async fn a_job_is_listed_under_each_group_it_is_in_and_shows_the_place_as_the_page_wrote_it(
    pool: PgPool,
) {
    let router = app(state(pool));
    let sentence = "Austin or Chicago or New York, United States";
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "jobfound", "status": "ok", "jobs": [
            job("Several cities", "https://jobfound.org/job/1", json!({"location": sentence, "places": ["United States"]})),
            job("One city", "https://jobfound.org/job/2", json!({"location": "Chicago", "places": ["United States"]})),
            job("Two cities", "https://careerviet.vn/job/3", json!({"location": "HN, HCM", "places": ["HN", "HCM"]})),
            job("Two regions", "https://jobfound.org/job/4", json!({"location": "London or Austin", "places": ["United States", "Europe"]})),
            job("No place", "https://jobfound.org/job/5", json!({}))]}]}),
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

    let groups = filters["locations"]
        .as_array()
        .unwrap()
        .iter()
        .map(|group| {
            (
                group["value"].as_str().unwrap().to_owned(),
                group["count"].as_i64().unwrap(),
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(
        groups,
        [
            ("United States".to_owned(), 3),
            ("Europe".to_owned(), 1),
            ("HCM".to_owned(), 1),
            ("HN".to_owned(), 1),
        ],
        "most common first and alphabetical among equals, a job in two groups counted in each, a job with none in no group"
    );

    assert_eq!(
        found("/jobs?location=United%20States").await,
        ["One city", "Several cities", "Two regions"]
    );
    assert_eq!(found("/jobs?location=HCM").await, ["Two cities"]);
    assert_eq!(found("/jobs?location=Europe").await, ["Two regions"]);
    assert_eq!(
        found("/jobs?location=HN%7CEurope").await,
        ["Two cities", "Two regions"]
    );
    // the place as the page wrote it still shows in the list
    let (_, list) = read(&router, "/jobs?location=United%20States&sort=title").await;
    assert_eq!(list["items"][1]["location"], sentence);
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
            job("A", "https://careerviet.vn/1", json!({"role": "Backend", "location": "HN", "places": ["HN"], "salary_level": "10 - 20 triệu"})),
            job("B", "https://careerviet.vn/2", json!({"role": "Backend", "location": "HN", "places": ["HN"], "salary_level": "10 - 20 triệu", "work_model": "Remote"})),
            job("C", "https://careerviet.vn/3", json!({"role": "Frontend", "location": "HCM", "places": ["HCM"]})),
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

// ---- the owner's buttons: import and scan ----

/// Register an account and return the `Cookie` header its session sends.
async fn sign_up(state: &AppState, username: &str) -> String {
    let (jar, _) = register(
        State(state.clone()),
        CookieJar::new(),
        Json(RegisterRequest {
            username: username.to_owned(),
            password: "a long enough password".to_owned(),
            recovery_email: None,
        }),
    )
    .await
    .unwrap();

    jar.iter()
        .map(|cookie| format!("{}={}", cookie.name(), cookie.value()))
        .collect::<Vec<_>>()
        .join("; ")
}

/// A call with a session (`cookie`) or a key (`key`) or neither.
async fn call(
    router: &Router,
    method: &str,
    uri: &str,
    who: (Option<&str>, Option<&str>),
    body: Option<Value>,
) -> (StatusCode, Value) {
    let mut request = Request::builder().method(method).uri(uri);
    if let Some(cookie) = who.0 {
        request = request.header("cookie", cookie);
    }
    if let Some(key) = who.1 {
        request = request.header("authorization", format!("Bearer {key}"));
    }
    let body = match body {
        Some(body) => {
            request = request.header("content-type", "application/json");
            Body::from(body.to_string())
        }
        None => Body::empty(),
    };

    send(router, request.body(body).expect("request should build")).await
}

fn import_body(titles: &[&str]) -> Value {
    json!({"jobs": titles.iter().map(|title| json!({
        "source": "itviec", "title": title, "company": "Acme",
        "url": format!("https://itviec.com/jobs/{}", title.replace(' ', "-")),
        "location": "HN", "places": ["HN"],
    })).collect::<Vec<_>>()})
}

/// Push every scan into the past, so that the hour already claimed does not get in the way of
/// the next step of a test.
async fn age_scans(pool: &PgPool) {
    sqlx::query(
        "UPDATE job_scans SET requested_at = requested_at - INTERVAL '2 hours', \
             slot = slot - INTERVAL '2 hours'",
    )
    .execute(pool)
    .await
    .unwrap();
}

#[sqlx::test]
async fn only_the_owner_may_import_or_scan_and_the_answer_says_which_way_it_failed(pool: PgPool) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let other = sign_up(&state, "ann").await;
    let import = || Some(import_body(&["Rust Developer"]));

    for (who, expected) in [
        (None, StatusCode::UNAUTHORIZED),
        (Some(other.as_str()), StatusCode::FORBIDDEN),
    ] {
        for (method, uri, body) in [
            ("POST", "/jobs/import", import()),
            ("GET", "/jobs/scan", None),
            ("POST", "/jobs/scan", None),
        ] {
            let (status, _) = call(&router, method, uri, (who, None), body).await;
            assert_eq!(status, expected, "{method} {uri} as {who:?}");
        }
    }
    // a key is not a session: the crawler's key opens the crawler's routes and nothing here
    let (status, _) = call(
        &router,
        "POST",
        "/jobs/scan",
        (None, Some(CRAWLER_KEY)),
        None,
    )
    .await;
    assert_eq!(status, StatusCode::UNAUTHORIZED);
    assert_eq!(count(&pool, "job_listings").await, 0);
    assert_eq!(count(&pool, "job_scans").await, 0);

    let owner = Some(owner.as_str());
    let (status, _) = call(&router, "POST", "/jobs/import", (owner, None), import()).await;
    assert_eq!(status, StatusCode::OK);
    let (status, _) = call(&router, "GET", "/jobs/scan", (owner, None), None).await;
    assert_eq!(status, StatusCode::OK);
    let (status, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(status, StatusCode::ACCEPTED);
}

#[sqlx::test]
async fn importing_a_file_again_refreshes_its_jobs_and_never_lists_them_twice(pool: PgPool) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let owner = Some(owner.as_str());

    let (_, first) = call(
        &router,
        "POST",
        "/jobs/import",
        (owner, None),
        Some(import_body(&["Rust Developer", "Go Developer"])),
    )
    .await;
    // the second file repeats one job, adds one, and names one twice itself
    let mut again = import_body(&["Rust Developer", "PHP Developer", "PHP Developer"]);
    again["jobs"]
        .as_array_mut()
        .unwrap()
        .push(json!({"source": "itviec", "title": "No address", "url": "http://itviec.com/x"}));
    let (status, second) = call(&router, "POST", "/jobs/import", (owner, None), Some(again)).await;
    let (_, list) = read(&router, "/jobs?source=itviec").await;

    assert_eq!(status, StatusCode::OK);
    assert_eq!(first, json!({"added": 2, "updated": 0, "skipped": 0}));
    assert_eq!(second, json!({"added": 1, "updated": 1, "skipped": 2}));
    assert_eq!(count(&pool, "job_listings").await, 3);
    assert_eq!(list["total"], 3);
    // the source has a row of its own, so the page can list it
    let (_, filters) = read(&router, "/jobs/filters").await;
    assert_eq!(
        (
            filters["sources"][0]["source"].clone(),
            filters["sources"][0]["status"].clone(),
            filters["sources"][0]["jobs"].clone()
        ),
        (json!("itviec"), json!("imported"), json!(3))
    );
}

#[sqlx::test]
async fn an_import_never_blanks_what_a_crawler_run_already_knew_and_never_touches_the_runs_status(
    pool: PgPool,
) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    // the crawler read this job in full and marked the source as blocked since
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "itviec", "status": "ok", "jobs": [job(
            "Rust Developer", "https://itviec.com/jobs/Rust-Developer",
            json!({"places": ["HN", "HCM"], "salary": "30 - 40 triệu", "salary_level": "30 - 50 triệu",
                   "salary_amount": 40.0, "experience_years": 4.5, "role": "Backend"}))]}]}),
    )
    .await;
    ingest(
        &router,
        Some(CRAWLER_KEY),
        json!({"runs": [{"source": "itviec", "status": "blocked", "message": "blocked from servers"}]}),
    )
    .await;

    // a spreadsheet has the text of the salary and a new work model, and no numbers
    let (_, summary) = call(
        &router,
        "POST",
        "/jobs/import",
        (Some(owner.as_str()), None),
        Some(json!({"jobs": [{
            "source": "itviec", "title": "Rust Developer", "url": "https://itviec.com/jobs/Rust-Developer",
            "company": "Acme", "work_model": "Hybrid",
        }]})),
    )
    .await;
    let row: (
        String,
        String,
        String,
        Option<f64>,
        Option<f64>,
        Vec<String>,
        String,
    ) = sqlx::query_as(
        "SELECT work_model, salary, salary_level, salary_amount, experience_years, places, role \
         FROM job_listings",
    )
    .fetch_one(&pool)
    .await
    .unwrap();
    let run: (String, String) =
        sqlx::query_as("SELECT status, message FROM job_source_runs WHERE source = 'itviec'")
            .fetch_one(&pool)
            .await
            .unwrap();

    assert_eq!(summary, json!({"added": 0, "updated": 1, "skipped": 0}));
    assert_eq!(
        row,
        (
            "Hybrid".to_owned(), // what the file had replaced the empty value
            "30 - 40 triệu".to_owned(),
            "30 - 50 triệu".to_owned(),
            Some(40.0),
            Some(4.5),
            vec!["HN".to_owned(), "HCM".to_owned()],
            "Backend".to_owned(),
        )
    );
    assert_eq!(
        run,
        ("blocked".to_owned(), "blocked from servers".to_owned())
    );
}

async fn claim(router: &Router) -> Value {
    let (status, answer) = call(
        router,
        "POST",
        "/internal/jobs/scans/claim",
        (None, Some(CRAWLER_KEY)),
        None,
    )
    .await;
    assert_eq!(status, StatusCode::OK);

    answer
}

async fn finish(router: &Router, id: &Value, outcome: &str) -> StatusCode {
    call(
        router,
        "POST",
        &format!("/internal/jobs/scans/{}/finish", id.as_str().unwrap()),
        (None, Some(CRAWLER_KEY)),
        Some(json!({ "outcome": outcome })),
    )
    .await
    .0
}

#[sqlx::test]
async fn a_click_is_a_request_the_crawler_claims_and_finishes_and_the_status_follows_it(
    pool: PgPool,
) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let owner = Some(owner.as_str());
    let status = || async {
        call(&router, "GET", "/jobs/scan", (owner, None), None)
            .await
            .1
    };

    assert_eq!(status().await["state"], "idle");

    let (code, requested) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::ACCEPTED);
    assert_eq!(
        (requested["state"].clone(), requested["kind"].clone()),
        (json!("requested"), json!("manual"))
    );
    // a second press while one waits is refused, not queued
    let (code, again) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::CONFLICT);
    assert_eq!(again["code"], "already_exists");

    let claimed = claim(&router).await;
    assert_eq!(claimed["scan"]["kind"], "manual");
    let id = claimed["scan"]["id"].clone();
    let running = status().await;
    assert_eq!(
        (running["state"].clone(), running["started_at"].is_null()),
        (json!("running"), false)
    );
    // the crawler asking again while it scans is told to wait, and no second scan starts
    assert_eq!(
        claim(&router).await,
        json!({"scan": null, "reason": "running"})
    );

    assert_eq!(finish(&router, &id, "ok").await, StatusCode::NO_CONTENT);
    // saying so twice is not an error
    assert_eq!(finish(&router, &id, "ok").await, StatusCode::NO_CONTENT);
    let done = status().await;
    assert_eq!(
        (done["state"].clone(), done["last_finished_at"].is_null()),
        (json!("idle"), false)
    );
    // the scan is over, so the next press is accepted at once: only the limit of the route holds it back
    let (code, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::ACCEPTED);
}

#[sqlx::test]
async fn the_button_takes_three_presses_a_minute_per_account_and_the_status_is_not_limited(
    pool: PgPool,
) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let owner = Some(owner.as_str());

    // three presses, each of a scan that is over before the next
    for _ in 0..3 {
        let (code, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
        assert_eq!(code, StatusCode::ACCEPTED);
        let claimed = claim(&router).await;
        assert_eq!(
            finish(&router, &claimed["scan"]["id"], "ok").await,
            StatusCode::NO_CONTENT
        );
    }

    // the fourth in the same minute is refused before it asks for anything
    let (code, refused) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(
        (code, refused["code"].clone()),
        (StatusCode::TOO_MANY_REQUESTS, json!("rate_limited"))
    );
    assert_eq!(count(&pool, "job_scans").await, 3);
    // the page asks how a scan goes every few seconds, which the limit does not count
    for _ in 0..10 {
        let (code, _) = call(&router, "GET", "/jobs/scan", (owner, None), None).await;
        assert_eq!(code, StatusCode::OK);
    }
}

#[sqlx::test]
async fn an_import_takes_three_requests_a_minute_per_account_and_scan_has_a_budget_of_its_own(
    pool: PgPool,
) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let owner = Some(owner.as_str());

    for number in 0..3 {
        let title = format!("Developer {number}");
        let (code, _) = call(
            &router,
            "POST",
            "/jobs/import",
            (owner, None),
            Some(import_body(&[title.as_str()])),
        )
        .await;
        assert_eq!(code, StatusCode::OK);
    }

    // the fourth in the same minute is refused before it stores anything
    let (code, refused) = call(
        &router,
        "POST",
        "/jobs/import",
        (owner, None),
        Some(import_body(&["Developer 3"])),
    )
    .await;
    assert_eq!(
        (code, refused["code"].clone()),
        (StatusCode::TOO_MANY_REQUESTS, json!("rate_limited"))
    );
    assert_eq!(count(&pool, "job_listings").await, 3);

    // importing does not use up the presses of Scan
    let (code, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::ACCEPTED);
}

#[sqlx::test]
async fn the_hour_is_scanned_once_on_its_own_and_a_click_neither_moves_it_nor_overlaps_it(
    pool: PgPool,
) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let owner = Some(owner.as_str());

    // nothing asked: the crawler's look claims the hour
    let hourly = claim(&router).await;
    assert_eq!(hourly["scan"]["kind"], "hourly");
    // a click while the hourly scan runs waits for the next press: it would only open a second browser
    let (code, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::CONFLICT);
    assert_eq!(claim(&router).await["reason"], "running");
    assert_eq!(
        finish(&router, &hourly["scan"]["id"], "ok").await,
        StatusCode::NO_CONTENT
    );
    // the hour was scanned: the next looks of the same hour have nothing to do
    assert_eq!(
        claim(&router).await,
        json!({"scan": null, "reason": "nothing_due"})
    );

    // a click in that same hour is scanned at once, and does not make the hour wait
    let (code, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::ACCEPTED);
    let manual = claim(&router).await;
    assert_eq!(manual["scan"]["kind"], "manual");
    assert_eq!(
        finish(&router, &manual["scan"]["id"], "failed").await,
        StatusCode::NO_CONTENT
    );
    assert_eq!(claim(&router).await["reason"], "nothing_due");

    // the next hour comes on its own, whatever was clicked before it
    age_scans(&pool).await;
    let (code, _) = call(&router, "POST", "/jobs/scan", (owner, None), None).await;
    assert_eq!(code, StatusCode::ACCEPTED);
    // a click that is waiting is claimed before the hour, and the hour is claimed after it
    let waiting = claim(&router).await;
    assert_eq!(waiting["scan"]["kind"], "manual");
    assert_eq!(claim(&router).await["reason"], "running");
    assert_eq!(
        finish(&router, &waiting["scan"]["id"], "ok").await,
        StatusCode::NO_CONTENT
    );
    assert_eq!(claim(&router).await["scan"]["kind"], "hourly");
}

#[sqlx::test]
async fn a_scan_nobody_finished_and_a_request_nobody_took_are_closed_and_do_not_block_the_next(
    pool: PgPool,
) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    // a scan that started two hours ago and never ended, and a request an hour old that was never claimed
    sqlx::query(
        "INSERT INTO job_scans (kind, requested_at, started_at) VALUES \
             ('manual', NOW() - INTERVAL '2 hours', NOW() - INTERVAL '2 hours'), \
             ('manual', NOW() - INTERVAL '1 hour', NULL)",
    )
    .execute(&pool)
    .await
    .unwrap();

    // to the owner both are over already
    let (_, status) = call(
        &router,
        "GET",
        "/jobs/scan",
        (Some(owner.as_str()), None),
        None,
    )
    .await;
    assert_eq!(status["state"], "idle");
    // and to the crawler: the hour is claimed, and the two are closed with their reasons
    assert_eq!(claim(&router).await["scan"]["kind"], "hourly");
    let outcomes: Vec<(bool, String)> = sqlx::query_as(
        "SELECT started_at IS NULL, outcome FROM job_scans WHERE kind = 'manual' ORDER BY requested_at",
    )
    .fetch_all(&pool)
    .await
    .unwrap();
    assert_eq!(
        outcomes,
        vec![
            (false, "abandoned".to_owned()),
            (true, "expired".to_owned())
        ]
    );
}

#[sqlx::test]
async fn the_crawlers_scan_routes_are_the_crawlers_alone(pool: PgPool) {
    let state = state(pool.clone());
    let router = app(state.clone());
    let owner = sign_up(&state, "synasapmob").await;
    let id = "00000000-0000-0000-0000-000000000000";
    let finish = format!("/internal/jobs/scans/{id}/finish");

    for who in [
        (None, None),
        (None, Some(SHOP_KEY)),
        (Some(owner.as_str()), None),
    ] {
        let (status, _) = call(&router, "POST", "/internal/jobs/scans/claim", who, None).await;
        assert_eq!(status, StatusCode::FORBIDDEN, "claim as {who:?}");
        let (status, _) = call(
            &router,
            "POST",
            &finish,
            who,
            Some(json!({"outcome": "ok"})),
        )
        .await;
        assert_eq!(status, StatusCode::FORBIDDEN, "finish as {who:?}");
    }
    assert_eq!(count(&pool, "job_scans").await, 0);

    let crawler = (None, Some(CRAWLER_KEY));
    let (status, _) = call(
        &router,
        "POST",
        &finish,
        crawler,
        Some(json!({"outcome": "ok"})),
    )
    .await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    let started = claim(&router).await;
    let (status, _) = call(
        &router,
        "POST",
        &format!(
            "/internal/jobs/scans/{}/finish",
            started["scan"]["id"].as_str().unwrap()
        ),
        crawler,
        Some(json!({"outcome": "great"})),
    )
    .await;
    assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
}
