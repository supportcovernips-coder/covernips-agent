import json, os, subprocess, time, requests
from make_post import make_post

STORE = "https://www.covernips.com"
MODEL = "gemini-3.8-flash"
DRY = os.getenv("DRY_RUN") == "true"

def buffer(query, variables=None):
    r = requests.post("https://api.buffer.com", json={"query": query, "variables": variables or {}},
                      headers={"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"]}, timeout=60)
    data = r.json()
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    return data["data"]

def pick_product():
    r = requests.get(STORE + "/products.json?limit=250", timeout=60)
    r.raise_for_status()
    items = [p for p in r.json()["products"] if p["images"] and any(v.get("available", True) for v in p["variants"])]
    return items[int(os.getenv("GITHUB_RUN_NUMBER", "0")) % len(items)]

def write_copy(p):
    prompt = ("Write a social post for this product. Return JSON with 'headline' (max 40 characters) and "
              "'caption' (max 350 characters, with 4 hashtags). Focus on outfits and comfort, not body parts. "
              "Use only facts given. No reviews, health claims, prices or discounts.\n"
              f"Title: {p['title']}\nDescription: {(p.get('body_html') or '')[:1500]}")
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                      headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=90,
                      json={"contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"responseMimeType": "application/json"}})
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])

def publish_image(path):
    def git(*args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    git("config", "user.name", "post-agent")
    git("config", "user.email", "agent@users.noreply.github.com")
    git("add", path)
    git("commit", "-m", "Add post image")
    git("push")
    time.sleep(15)
    return f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{git('rev-parse', 'HEAD')}/{path}"

def main():
    product = pick_product()
    copy = write_copy(product)
    link = f"{STORE}/products/{product['handle']}"
    os.makedirs("posts", exist_ok=True)
    path = f"posts/{int(time.time())}.jpg"
    with open("photo.tmp", "wb") as f:
        f.write(requests.get(product["images"][0]["src"], timeout=60).content)
    make_post("photo.tmp", copy["headline"], path)
    text = f"{copy['caption']}\n{link}"
    orgs = buffer("query { account { organizations { id } } }")["account"]["organizations"]
    channels = buffer("""query($id: OrganizationId!) { channels(input: {organizationId: $id}) {
        id service metadata { ... on PinterestMetadata { boards { serviceId name } } } } }""",
        {"id": orgs[0]["id"]})["channels"]
    print(product["title"], text, [c["service"] for c in channels], sep="\n")
    url = publish_image(path)
    print("Preview:", url)
    if DRY:
        return
    failed = False
    for c in channels:
        s = c["service"]
        if s == "instagram":
            meta = {"instagram": {"type": "post", "shouldShareToFeed": True}}
        elif s == "facebook":
            meta = {"facebook": {"type": "post"}}
        elif s == "pinterest":
            meta = {"pinterest": {"title": copy["headline"], "url": link,
                                  "boardServiceId": c["metadata"]["boards"][0]["serviceId"]}}
        else:
            continue
        result = buffer("""mutation($input: CreatePostInput!) { createPost(input: $input) {
            ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""",
            {"input": {"channelId": c["id"], "text": text, "schedulingType": "automatic",
                       "mode": "shareNow", "assets": [{"image": {"url": url}}], "metadata": meta}})["createPost"]
        print(s, result)
        failed = failed or "message" in result
    if failed:
        raise SystemExit("Some posts failed")

if __name__ == "__main__":
    main()
