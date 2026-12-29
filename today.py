import datetime
import hashlib
import os
import shutil
import sys
import tempfile
import time
from dateutil import relativedelta
from lxml import etree
import requests

# Fine-grained personal access token with All Repositories access:
# Account permissions: read:Followers, read:Starring, read:Watching
# Repository permissions: read:Commit statuses, read:Contents, read:Metadata
HEADERS = {}
USER_NAME = os.environ.get("USER_NAME") or "EduardoMango"
START_DATE = datetime.datetime(2022, 3, 1)
PANEL_WIDTH = 62
CACHE_COMMENT_LINES = 7
OWNER_ID = None

QUERY_COUNT = {
    "user_getter": 0,
    "follower_getter": 0,
    "graph_repos_stars": 0,
    "recursive_loc": 0,
    "loc_query": 0,
}

LANG_LAYOUT = {
    "en": {
        "uptime_prefix": ". Uptime:",
        "repo_prefix": ". Repos:",
        "repo_mid": " {Contributed: ",
        "repo_end": "} | Stars:",
        "commit_prefix": ". Commits:",
        "commit_mid": " | Followers:",
        "loc_prefix": ". Lines of Code on GitHub:",
    },
    "es": {
        "uptime_prefix": ". Uptime:",
        "repo_prefix": ". Repos:",
        "repo_mid": " {Contribuidos: ",
        "repo_end": "} | Stars:",
        "commit_prefix": ". Commits:",
        "commit_mid": " | Seguidores:",
        "loc_prefix": ". Líneas de Código:",
    },
}

SVG_TARGETS = [
    ("dark_mode.svg", "en"),
    ("light_mode.svg", "en"),
    ("dark_mode_es.svg", "es"),
    ("light_mode_es.svg", "es"),
]


def make_dots_exact(space: int) -> str:
    """Return a dot leader of exact display width `space`."""
    if space <= 0:
        return ""
    if space == 1:
        return " "
    if space == 2:
        return "  "
    return " " + ("." * (space - 2)) + " "


def format_uptime(start_date: datetime.datetime, lang: str = "en") -> str:
    """Return elapsed time since start_date formatted in EN or ES."""
    diff = relativedelta.relativedelta(datetime.datetime.today(), start_date)
    if lang == "es":
        years_label = "año" if diff.years == 1 else "años"
        months_label = "mes" if diff.months == 1 else "meses"
    else:
        years_label = "year" if diff.years == 1 else "years"
        months_label = "month" if diff.months == 1 else "months"
    return f"{diff.years} {years_label}, {diff.months} {months_label}"


def format_number(value) -> str:
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def simple_request(func_name, query, variables):
    """Execute a GitHub GraphQL v4 request or raise on failure."""
    request = requests.post(
        "https://api.github.com/graphql",
        json={"query": query, "variables": variables},
        headers=HEADERS,
        timeout=30,
    )
    if request.status_code == 200:
        payload = request.json()
        if "errors" in payload:
            raise Exception(func_name, "GraphQL errors:", payload["errors"], QUERY_COUNT)
        return request
    raise Exception(func_name, "has failed with", request.status_code, request.text, QUERY_COUNT)


def query_count(funct_id):
    QUERY_COUNT[funct_id] += 1


def user_getter(username):
    """Return account ID and creation date for username."""
    query_count("user_getter")
    query = """
    query($login: String!) {
        user(login: $login) {
            id
            createdAt
        }
    }"""
    request = simple_request(user_getter.__name__, query, {"login": username})
    user = request.json()["data"]["user"]
    return {"id": user["id"]}, user["createdAt"]


def follower_getter(username):
    """Return follower count for username."""
    query_count("follower_getter")
    query = """
    query($login: String!) {
        user(login: $login) {
            followers {
                totalCount
            }
        }
    }"""
    request = simple_request(follower_getter.__name__, query, {"login": username})
    return int(request.json()["data"]["user"]["followers"]["totalCount"])


def graph_repos_stars(count_type, owner_affiliation, cursor=None, total=0):
    """Return total repository count or total star count across all pages."""
    query_count("graph_repos_stars")
    query = """
    query($owner_affiliation: [RepositoryAffiliation], $login: String!, $cursor: String) {
        user(login: $login) {
            repositories(first: 100, after: $cursor, ownerAffiliations: $owner_affiliation) {
                totalCount
                edges {
                    node {
                        ... on Repository {
                            stargazers {
                                totalCount
                            }
                        }
                    }
                }
                pageInfo {
                    endCursor
                    hasNextPage
                }
            }
        }
    }"""
    variables = {"owner_affiliation": owner_affiliation, "login": USER_NAME, "cursor": cursor}
    request = simple_request(graph_repos_stars.__name__, query, variables)
    repos = request.json()["data"]["user"]["repositories"]
    if count_type == "repos":
        return repos["totalCount"]
    if count_type == "stars":
        total += sum(node["node"]["stargazers"]["totalCount"] for node in repos["edges"])
        if repos["pageInfo"]["hasNextPage"]:
            return graph_repos_stars(count_type, owner_affiliation, repos["pageInfo"]["endCursor"], total)
        return total
    raise ValueError(f"Unknown count_type: {count_type}")


def cache_path() -> str:
    os.makedirs("cache", exist_ok=True)
    return os.path.join("cache", hashlib.sha256(USER_NAME.encode("utf-8")).hexdigest() + ".txt")


def force_close_file(data, cache_comment):
    filename = cache_path()
    with open(filename, "w", encoding="utf-8") as f:
        f.writelines(cache_comment)
        f.writelines(data)
    print(f"Partial cache data saved to {filename}.")


def recursive_loc(owner, repo_name, data, cache_comment, addition_total=0, deletion_total=0, my_commits=0, cursor=None):
    """Paginate through commit history of a repository to sum additions/deletions authored by OWNER_ID."""
    query_count("recursive_loc")
    query = """
    query($repo_name: String!, $owner: String!, $cursor: String) {
        repository(name: $repo_name, owner: $owner) {
            defaultBranchRef {
                target {
                    ... on Commit {
                        history(first: 100, after: $cursor) {
                            totalCount
                            edges {
                                node {
                                    ... on Commit {
                                        committedDate
                                    }
                                    author {
                                        user {
                                            id
                                        }
                                    }
                                    deletions
                                    additions
                                }
                            }
                            pageInfo {
                                endCursor
                                hasNextPage
                            }
                        }
                    }
                }
            }
        }
    }"""
    variables = {"repo_name": repo_name, "owner": owner, "cursor": cursor}
    request = requests.post(
        "https://api.github.com/graphql",
        json={"query": query, "variables": variables},
        headers=HEADERS,
        timeout=30,
    )
    if request.status_code == 200:
        payload = request.json()
        if "errors" in payload:
            force_close_file(data, cache_comment)
            raise Exception("recursive_loc GraphQL errors:", payload["errors"], QUERY_COUNT)
        branch = (payload.get("data", {}).get("repository") or {}).get("defaultBranchRef")
        if branch is None:
            return 0, 0, 0
        history = branch["target"]["history"]
        for edge in history["edges"]:
            node = edge["node"]
            author_user = (node.get("author") or {}).get("user")
            if author_user == OWNER_ID:
                my_commits += 1
                addition_total += node["additions"]
                deletion_total += node["deletions"]
        if not history["edges"] or not history["pageInfo"]["hasNextPage"]:
            return addition_total, deletion_total, my_commits
        return recursive_loc(
            owner,
            repo_name,
            data,
            cache_comment,
            addition_total,
            deletion_total,
            my_commits,
            history["pageInfo"]["endCursor"],
        )
    force_close_file(data, cache_comment)
    if request.status_code == 403:
        raise Exception("Too many requests in a short amount of time! Hit GitHub anti-abuse limit.")
    raise Exception("recursive_loc() has failed with", request.status_code, request.text, QUERY_COUNT)


def loc_query(owner_affiliation, comment_size=CACHE_COMMENT_LINES, force_cache=False, cursor=None, edges=None):
    """Query all accessible repositories and compute cached LOC totals."""
    if edges is None:
        edges = []
    query_count("loc_query")
    query = """
    query($owner_affiliation: [RepositoryAffiliation], $login: String!, $cursor: String) {
        user(login: $login) {
            repositories(first: 60, after: $cursor, ownerAffiliations: $owner_affiliation) {
                edges {
                    node {
                        ... on Repository {
                            nameWithOwner
                            defaultBranchRef {
                                target {
                                    ... on Commit {
                                        history {
                                            totalCount
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                pageInfo {
                    endCursor
                    hasNextPage
                }
            }
        }
    }"""
    variables = {"owner_affiliation": owner_affiliation, "login": USER_NAME, "cursor": cursor}
    request = simple_request(loc_query.__name__, query, variables)
    repos = request.json()["data"]["user"]["repositories"]
    edges = edges + repos["edges"]
    if repos["pageInfo"]["hasNextPage"]:
        return loc_query(owner_affiliation, comment_size, force_cache, repos["pageInfo"]["endCursor"], edges)
    return cache_builder(edges, comment_size, force_cache)


def flush_cache(edges, filename, comment_size):
    data = []
    if comment_size > 0 and os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            data = f.readlines()[:comment_size]
    if len(data) < comment_size:
        data.extend(["Cache header line for GitHub profile LOC tracking.\n"] * (comment_size - len(data)))
    with open(filename, "w", encoding="utf-8") as f:
        f.writelines(data)
        for edge in edges:
            repo_hash = hashlib.sha256(edge["node"]["nameWithOwner"].encode("utf-8")).hexdigest()
            f.write(f"{repo_hash} 0 0 0 0\n")


def cache_builder(edges, comment_size, force_cache, loc_add=0, loc_del=0):
    cached = True
    filename = cache_path()
    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = f.readlines()
    except FileNotFoundError:
        data = ["Cache header line for GitHub profile LOC tracking.\n"] * comment_size
        with open(filename, "w", encoding="utf-8") as f:
            f.writelines(data)

    if len(data) - comment_size != len(edges) or force_cache:
        cached = False
        flush_cache(edges, filename, comment_size)
        with open(filename, "r", encoding="utf-8") as f:
            data = f.readlines()

    cache_comment = data[:comment_size]
    data = data[comment_size:]
    for index, edge in enumerate(edges):
        repo_hash, commit_count, *_ = data[index].split()
        expected_hash = hashlib.sha256(edge["node"]["nameWithOwner"].encode("utf-8")).hexdigest()
        if repo_hash == expected_hash:
            branch = edge["node"].get("defaultBranchRef")
            if branch is None:
                data[index] = f"{repo_hash} 0 0 0 0\n"
                continue
            total_commits = branch["target"]["history"]["totalCount"]
            if int(commit_count) != total_commits:
                owner, repo_name = edge["node"]["nameWithOwner"].split("/")
                add_count, del_count, my_commits = recursive_loc(owner, repo_name, data, cache_comment)
                data[index] = f"{repo_hash} {total_commits} {my_commits} {add_count} {del_count}\n"

    with open(filename, "w", encoding="utf-8") as f:
        f.writelines(cache_comment)
        f.writelines(data)

    for line in data:
        parts = line.split()
        loc_add += int(parts[3])
        loc_del += int(parts[4])
    return [loc_add, loc_del, loc_add - loc_del, cached]


def commit_counter(comment_size):
    total_commits = 0
    with open(cache_path(), "r", encoding="utf-8") as f:
        data = f.readlines()[comment_size:]
    for line in data:
        total_commits += int(line.split()[2])
    return total_commits


def find_and_replace(root, element_id, new_text):
    element = root.find(f".//*[@id='{element_id}']")
    if element is not None:
        element.text = new_text


def svg_overwrite(filename, lang, age_data, commit_data, star_data, repo_data, contrib_data, follower_data, loc_data):
    """Parse an SVG file and update all dynamic elements keeping exact 62-column alignment."""
    layout = LANG_LAYOUT[lang]
    tree = etree.parse(filename)
    root = tree.getroot()

    age_str = str(age_data)
    repo_str = format_number(repo_data)
    contrib_str = format_number(contrib_data)
    star_str = format_number(star_data)
    commit_str = format_number(commit_data)
    follower_str = format_number(follower_data)
    loc_add_str = format_number(loc_data[0])
    loc_del_str = format_number(loc_data[1])
    loc_total_str = format_number(loc_data[2])

    # Uptime
    uptime_space = PANEL_WIDTH - len(layout["uptime_prefix"]) - len(age_str)
    find_and_replace(root, "age_data_dots", make_dots_exact(uptime_space))
    find_and_replace(root, "age_data", age_str)

    # Repos & Stars
    repo_space = max(3, 8 - len(repo_str))
    star_space = PANEL_WIDTH - (
        len(layout["repo_prefix"]) + repo_space + len(repo_str)
        + len(layout["repo_mid"]) + len(contrib_str)
        + len(layout["repo_end"]) + len(star_str)
    )
    find_and_replace(root, "repo_data_dots", make_dots_exact(repo_space))
    find_and_replace(root, "repo_data", repo_str)
    find_and_replace(root, "contrib_data", contrib_str)
    find_and_replace(root, "star_data_dots", make_dots_exact(star_space))
    find_and_replace(root, "star_data", star_str)

    # Commits & Followers
    commit_space = max(3, 34 - len(layout["commit_prefix"]) - len(commit_str))
    follower_space = PANEL_WIDTH - (
        len(layout["commit_prefix"]) + commit_space + len(commit_str)
        + len(layout["commit_mid"]) + len(follower_str)
    )
    find_and_replace(root, "commit_data_dots", make_dots_exact(commit_space))
    find_and_replace(root, "commit_data", commit_str)
    find_and_replace(root, "follower_data_dots", make_dots_exact(follower_space))
    find_and_replace(root, "follower_data", follower_str)

    # Lines of Code
    loc_space = PANEL_WIDTH - (
        len(layout["loc_prefix"]) + len(loc_total_str) + 3 + len(loc_add_str) + 4 + len(loc_del_str) + 4
    )
    find_and_replace(root, "loc_data_dots", make_dots_exact(loc_space))
    find_and_replace(root, "loc_data", loc_total_str)
    find_and_replace(root, "loc_add", loc_add_str)
    find_and_replace(root, "loc_del", loc_del_str)

    tree.write(filename, encoding="utf-8", xml_declaration=True)


def extract_panel_lines(svg_path: str) -> list[str]:
    """Extract rendered text lines from the right-hand info panel of an SVG."""
    tree = etree.parse(svg_path)
    root = tree.getroot()
    texts = root.findall("{http://www.w3.org/2000/svg}text")
    panel = texts[1]
    raw = "".join(panel.itertext())
    return [line for line in raw.split("\n") if line]


def run_svg_format_test():
    """Validate SVG formatting and exact 62-col alignment on temporary copies."""
    samples = [
        {
            "label": "zeros",
            "commits": 0,
            "stars": 0,
            "repos": 0,
            "contrib": 0,
            "followers": 0,
            "loc": [0, 0, 0],
        },
        {
            "label": "medium",
            "commits": 1482,
            "stars": 37,
            "repos": 42,
            "contrib": 58,
            "followers": 24,
            "loc": [312450, 89120, 223330],
        },
        {
            "label": "large",
            "commits": 12482,
            "stars": 1340,
            "repos": 120,
            "contrib": 245,
            "followers": 980,
            "loc": [1312450, 289120, 1023330],
        },
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        for sample in samples:
            for svg_file, lang in SVG_TARGETS:
                tmp_path = os.path.join(tmpdir, svg_file)
                shutil.copy2(svg_file, tmp_path)
                age_str = format_uptime(START_DATE, lang)
                svg_overwrite(
                    tmp_path,
                    lang,
                    age_str,
                    sample["commits"],
                    sample["stars"],
                    sample["repos"],
                    sample["contrib"],
                    sample["followers"],
                    sample["loc"],
                )
                lines = extract_panel_lines(tmp_path)
                for line in lines:
                    if line == ". ":
                        continue
                    assert len(line) == PANEL_WIDTH, (
                        f"[{sample['label']}] {svg_file}: expected {PANEL_WIDTH} cols, "
                        f"got {len(line)} for {line!r}"
                    )
            print(f"PASS [{sample['label']}]: all 4 SVGs aligned to {PANEL_WIDTH} columns")
    print("All SVG format tests passed.")


def perf_counter(funct, *args):
    start = time.perf_counter()
    result = funct(*args)
    return result, time.perf_counter() - start


def formatter(label, elapsed):
    unit = f"{elapsed:.4f} s" if elapsed > 1 else f"{elapsed * 1000:.4f} ms"
    print(f"   {label:<22} {unit:>12}")


def main():
    global HEADERS, OWNER_ID

    if "--test-svg-format" in sys.argv:
        run_svg_format_test()
        return

    token = os.environ.get("ACCESS_TOKEN")
    if not token:
        raise RuntimeError("Missing ACCESS_TOKEN environment variable.")
    HEADERS = {"authorization": f"token {token}"}

    print("Calculation times:")
    user_data, user_time = perf_counter(user_getter, USER_NAME)
    OWNER_ID, _acc_date = user_data
    formatter("account data:", user_time)

    age_en, age_time = perf_counter(format_uptime, START_DATE, "en")
    age_es = format_uptime(START_DATE, "es")
    formatter("uptime calculation:", age_time)

    total_loc, loc_time = perf_counter(
        loc_query, ["OWNER", "COLLABORATOR", "ORGANIZATION_MEMBER"], CACHE_COMMENT_LINES
    )
    formatter("LOC (cached):" if total_loc[-1] else "LOC (no cache):", loc_time)

    commit_data, commit_time = perf_counter(commit_counter, CACHE_COMMENT_LINES)
    formatter("commits:", commit_time)

    star_data, star_time = perf_counter(graph_repos_stars, "stars", ["OWNER"])
    formatter("stars:", star_time)

    repo_data, repo_time = perf_counter(graph_repos_stars, "repos", ["OWNER"])
    contrib_data, contrib_time = perf_counter(
        graph_repos_stars, "repos", ["OWNER", "COLLABORATOR", "ORGANIZATION_MEMBER"]
    )
    formatter("repos:", repo_time + contrib_time)

    follower_data, follower_time = perf_counter(follower_getter, USER_NAME)
    formatter("followers:", follower_time)

    for svg_file, lang in SVG_TARGETS:
        age_value = age_es if lang == "es" else age_en
        svg_overwrite(
            svg_file,
            lang,
            age_value,
            commit_data,
            star_data,
            repo_data,
            contrib_data,
            follower_data,
            total_loc[:-1],
        )

    print("Total GitHub GraphQL API calls:", sum(QUERY_COUNT.values()))
    for funct_name, count in QUERY_COUNT.items():
        print(f"   {funct_name:<25} {count:>4}")


if __name__ == "__main__":
    main()
