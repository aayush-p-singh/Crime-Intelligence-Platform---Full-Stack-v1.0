import { test } from "node:test";
import assert from "node:assert/strict";
import { createApiClient, ApiError } from "../src/lib/http.ts";
import { formatMetric, completeSum, historicalTrend } from "../src/lib/metrics.ts";

test("missing values stay unavailable; genuine zero stays zero", () => {
  for (const value of [null, undefined, NaN, Infinity])
    assert.equal(formatMetric(value), "Data unavailable");
  assert.equal(formatMetric(0), "0");
  assert.equal(formatMetric(5824946), "5,824,946");
  assert.equal(completeSum([1, null]), null);
  assert.equal(completeSum([]), null);
  assert.equal(completeSum([0, 2]), 2);
});
test("historical charts use actual annual values and propagate gaps", () => {
  assert.deepEqual(
    historicalTrend([
      { crime2020: 10, crime2021: null, crime2022: 0 },
      { crime2020: 5, crime2021: 2, crime2022: 3 },
    ]),
    [
      { name: "2020", value: 15 },
      { name: "2021", value: null },
      { name: "2022", value: 3 },
    ],
  );
});
const session = (overrides = {}) => ({
  token: async () => "old",
  refresh: async () => "new",
  expired: () => {},
  ...overrides,
});
test("public reads omit bearer and cookies", async () => {
  const client = createApiClient("http://local", session(), async (url, options) => {
    assert.equal(url, "http://local/states");
    assert.equal(new Headers(options?.headers).has("Authorization"), false);
    assert.equal(options?.credentials, "omit");
    return Response.json(["delhi"]);
  });
  assert.deepEqual(await client("/states"), ["delhi"]);
});
test("protected calls refresh once on 401 and attach new bearer", async () => {
  let calls = 0;
  const client = createApiClient("", session(), async (_, options) => {
    assert.equal(
      new Headers(options?.headers).get("Authorization"),
      `Bearer ${++calls === 1 ? "old" : "new"}`,
    );
    return calls === 1 ? Response.json({}, { status: 401 }) : Response.json({ reply: "320,274" });
  });
  assert.deepEqual(await client("/api/officer", {}, true), { reply: "320,274" });
  assert.equal(calls, 2);
});
test("missing and expired sessions request login without unauthenticated protected fetch", async () => {
  let expired = 0,
    calls = 0;
  const client = createApiClient(
    "",
    session({ token: async () => null, expired: () => expired++ }),
    async () => {
      calls++;
      return Response.json({});
    },
  );
  await assert.rejects(client("/private", {}, true), (e: ApiError) => e.status === 401);
  assert.equal(expired, 1);
  assert.equal(calls, 0);
});
test("rejected refresh ends in authentication failure", async () => {
  let expired = 0,
    calls = 0;
  const client = createApiClient(
    "",
    session({ refresh: async () => null, expired: () => expired++ }),
    async () => {
      calls++;
      return Response.json(
        { error: { code: "INVALID_TOKEN", message: "Sign in again." } },
        { status: 401 },
      );
    },
  );
  await assert.rejects(client("/private", {}, true), (e: ApiError) => e.code === "INVALID_TOKEN");
  assert.equal(calls, 1);
  assert.equal(expired, 1);
});
test("network and API errors have stable messages", async () => {
  await assert.rejects(
    createApiClient("", session(), async () => {
      throw Error("private");
    })("/states"),
    (e: ApiError) => e.code === "NETWORK_UNAVAILABLE" && !e.message.includes("private"),
  );
  await assert.rejects(
    createApiClient("", session(), async () =>
      Response.json(
        { error: { code: "DATABASE_UNAVAILABLE", message: "Historical database unavailable." } },
        { status: 503 },
      ),
    )("/states"),
    (e: ApiError) => e.code === "DATABASE_UNAVAILABLE",
  );
});
test("voice uploads preserve browser multipart boundary and return binary", async () => {
  const form = new FormData();
  form.append("audio", new Blob(["sample"]), "audio.webm");
  const client = createApiClient("", session(), async (_, options) => {
    assert.equal(new Headers(options?.headers).has("Content-Type"), false);
    return new Response(new Blob(["wave"]));
  });
  const result = await client<Blob>("/voice", { method: "POST", body: form }, true, true);
  assert.equal(await result.text(), "wave");
});
