import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, setUnauthorizedHandler, tokenStore } from "../api/client.js";

const reply = (status, body) => Promise.resolve({ status, ok: status >= 200 && status < 300, json: async () => body });

beforeEach(() => {
  globalThis.fetch = vi.fn();
});
afterEach(() => setUnauthorizedHandler(null));

describe("api client", () => {
  it("sends the bearer token and JSON body", async () => {
    tokenStore.set("tok");
    fetch.mockReturnValueOnce(reply(200, { ok: true }));
    await api.coordinate("Coordinate flood response", [3, 4]);
    const [url, init] = fetch.mock.calls[0];
    expect(url).toBe("/api/emergency/coordinate");
    expect(init.headers.Authorization).toBe("Bearer tok");
    expect(JSON.parse(init.body)).toEqual({ goal: "Coordinate flood response", attachment_ids: [3, 4] });
  });

  it("does not send a token to the login endpoint", async () => {
    tokenStore.set("old");
    fetch.mockReturnValueOnce(reply(200, { access_token: "t" }));
    await api.login("u", "p");
    expect(fetch.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });

  it("refuses to call protected endpoints without a token", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    await expect(api.list("/incidents")).rejects.toMatchObject({ status: 401 });
    expect(fetch).not.toHaveBeenCalled();
    expect(handler).toHaveBeenCalled();
  });

  it("clears the session on a 401 from the server", async () => {
    tokenStore.set("expired");
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValueOnce(reply(401, { detail: "Invalid" }));
    await expect(api.me()).rejects.toBeInstanceOf(ApiError);
    expect(tokenStore.get()).toBeNull();
    expect(handler).toHaveBeenCalled();
  });

  it("shows plain-text details but hides validation arrays and server error text", async () => {
    tokenStore.set("t");
    fetch.mockReturnValueOnce(reply(400, { detail: "File is too large." }));
    await expect(api.list("/x")).rejects.toMatchObject({ message: "File is too large." });
    fetch.mockReturnValueOnce(reply(422, { detail: [{ msg: "internal field names" }] }));
    await expect(api.list("/x")).rejects.toMatchObject({ message: "The request was rejected." });
    fetch.mockReturnValueOnce(reply(500, { detail: "Traceback: secret" }));
    const error = await api.list("/x").catch((e) => e);
    expect(error.message).not.toContain("Traceback");
    expect(error.message).toContain("could not complete");
  });

  it("reports a network failure clearly", async () => {
    tokenStore.set("t");
    fetch.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await expect(api.list("/x")).rejects.toMatchObject({ status: 0, message: expect.stringContaining("Cannot connect") });
  });

  it("uploads as multipart without forcing a content type", async () => {
    tokenStore.set("t");
    fetch.mockReturnValueOnce(reply(201, { attachment_id: 9 }));
    await api.uploadAttachment(new File(["hi"], "a.txt"));
    const init = fetch.mock.calls[0][1];
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.headers["Content-Type"]).toBeUndefined();
  });
});
