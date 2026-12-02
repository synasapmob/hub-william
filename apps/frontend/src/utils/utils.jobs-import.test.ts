import { describe, expect, it } from "vitest";

import { JobsFileError, parseCsv, parseJobsFile } from "./utils.jobs-import";

const BYTE_ORDER_MARK = String.fromCharCode(0xfeff);

/** What the job crawler tool writes: a byte order mark, then these columns. */
const HEADER =
  "source,role,title,company,location,salary,experience,work_model,posted,url";

const CSV = [
  BYTE_ORDER_MARK + HEADER,
  'ITviec,Backend,"Senior Rust Developer, Payments",Acme,"HN, HCM",30 - 40 triệu,4-5 years,Hybrid,Created at 29-11-2026,https://itviec.com/jobs/rust-1',
  'Startup.jobs,,"The ""Staff"" Engineer",Globex,United States,,,Remote,Edited at 01-12-2026,https://startup.jobs/staff',
  "Employment Hero,Software Engineer,Software Engineer,Betashares,Asia-Pacific,A$110k - A$120k,Associate,Hybrid,,https://employmenthero.com/jobs/position/x/",
].join("\r\n");

describe("parseCsv", () => {
  it("reads quoted cells with commas, doubled quotes and line breaks, and either line end", () => {
    expect(parseCsv('a,"b, c","say ""hi""","two\nlines"\r\nd,e,f,g\n')).toEqual(
      [
        ["a", "b, c", 'say "hi"', "two\nlines"],
        ["d", "e", "f", "g"],
      ],
    );
  });

  it("drops the byte order mark and blank lines, and keeps a last row with no line end", () => {
    expect(parseCsv(`${BYTE_ORDER_MARK}x,y\n\n1,2`)).toEqual([
      ["x", "y"],
      ["1", "2"],
    ]);
  });
});

describe("parseJobsFile of a jobs.csv", () => {
  it("turns a row of the sheet into a job, with the site's name as the crawler spells it", () => {
    const { rows, skipped } = parseJobsFile("jobs.csv", CSV);

    expect(skipped).toBe(0);
    expect(rows.map((row) => row.source)).toEqual([
      "itviec",
      "startupjobs",
      "employmenthero",
    ]);
    expect(rows[0]).toEqual({
      company: "Acme",
      experience: "4-5 years",
      experienceYears: null,
      location: "HN, HCM",
      places: ["HN", "HCM"],
      postedOn: "2026-11-29",
      role: "Backend",
      salary: "30 - 40 triệu",
      salaryAmount: null,
      salaryLevel: "",
      source: "itviec",
      title: "Senior Rust Developer, Payments",
      url: "https://itviec.com/jobs/rust-1",
      workModel: "Hybrid",
    });
  });

  it("reads the day of a created or an edited date and leaves a job with no date without one", () => {
    const { rows } = parseJobsFile("jobs.csv", CSV);

    expect(rows.map((row) => row.postedOn)).toEqual([
      "2026-11-29",
      "2026-12-01",
      null,
    ]);
    expect(rows[1].title).toBe('The "Staff" Engineer');
  });

  it("takes a place that is not a group of the tool as Other, and an empty one as no group", () => {
    const { rows } = parseJobsFile(
      "jobs.csv",
      [
        HEADER,
        "ITviec,,A,,Hà Nội,,,,,https://itviec.com/a",
        "ITviec,,B,,,,,,,https://itviec.com/b",
      ].join("\n"),
    );

    expect(rows.map((row) => row.places)).toEqual([["Other"], []]);
  });

  it("leaves out a row with no title, no address or a site the page does not know, and counts it", () => {
    const { rows, skipped } = parseJobsFile(
      "jobs.csv",
      [
        HEADER,
        "ITviec,,Fine,,HN,,,,,https://itviec.com/ok",
        "ITviec,,,,HN,,,,,https://itviec.com/no-title",
        "ITviec,,No address,,HN,,,,,",
        "Monster,,Unknown site,,HN,,,,,https://monster.test/1",
      ].join("\n"),
    );

    expect(rows.map((row) => row.title)).toEqual(["Fine"]);
    expect(skipped).toBe(3);
  });

  it("refuses a day that does not exist, so one bad cell cannot make the API refuse the whole file", () => {
    const { rows } = parseJobsFile(
      "jobs.csv",
      [
        HEADER,
        "ITviec,,A,,HN,,,,Created at 31-02-2026,https://itviec.com/a",
      ].join("\n"),
    );

    expect(rows[0].postedOn).toBeNull();
  });
});

describe("parseJobsFile of a jobs.json", () => {
  const job = {
    company: "Acme",
    experience: "4-5 years",
    experience_years: 4.5,
    location: "Hà Nội",
    places: ["HN"],
    posted_on: "2026-11-29",
    role: "Backend",
    salary: "30 - 40 triệu",
    salary_amount: 40,
    salary_level: "30 - 50 triệu",
    scraped_at: "2026-12-02T10:00:00",
    source: "CareerViet",
    tags: ["Rust"],
    title: "Senior Rust Developer",
    url: "https://careerviet.vn/job/1",
    work_model: "",
  };

  it("keeps everything the page can show, the numbers and the groups included", () => {
    const { rows } = parseJobsFile("jobs.json", JSON.stringify([job]));

    expect(rows[0]).toMatchObject({
      experienceYears: 4.5,
      location: "Hà Nội",
      places: ["HN"],
      postedOn: "2026-11-29",
      salaryAmount: 40,
      salaryLevel: "30 - 50 triệu",
      source: "careerviet",
    });
  });

  it("is recognised by what is in it as well as by its name, and may be an object with a jobs list", () => {
    expect(
      parseJobsFile("export.txt", JSON.stringify({ jobs: [job] })).rows,
    ).toHaveLength(1);
  });

  it("counts an item that is not an object as skipped", () => {
    const { rows, skipped } = parseJobsFile(
      "jobs.json",
      JSON.stringify([job, "text", null, 4]),
    );

    expect([rows.length, skipped]).toEqual([1, 3]);
  });
});

describe("parseJobsFile refusals", () => {
  it("says what is wrong with a file it cannot use", () => {
    expect(() => parseJobsFile("jobs.json", "[1, 2")).toThrow(
      new JobsFileError("This file is not valid JSON."),
    );
    expect(() => parseJobsFile("jobs.json", '{"a": 1}')).toThrow(
      /not a list of jobs/,
    );
    expect(() => parseJobsFile("notes.csv", "name,age\nann,3")).toThrow(
      /no title and url columns/,
    );
    expect(() => parseJobsFile("jobs.csv", HEADER)).toThrow(
      /No row of this file could be imported/,
    );
    expect(() => parseJobsFile("jobs.csv", "")).toThrow(JobsFileError);
  });
});
