import requests
import chromadb
from bs4 import BeautifulSoup

URLS = [
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/what-is-cloud-computing.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/six-advantages-of-cloud-computing.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/types-of-cloud-computing.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/global-infrastructure.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/security-and-compliance.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-risk-and-compliance/shared-responsibility-model.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/compute-services.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/storage-services.html",
    "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/database.html",
    "https://docs.aws.amazon.com/aws-certification/latest/cloud-practitioner-02/cloud-practitioner-02.html",
]

def fetch_text(url):
    resp = requests.get(url, timeout=30)        # never wait forever
    resp.raise_for_status()                     # turn a 404/500 into an error instead of silently going on
    html = resp.content

    id = "main-col-body"
    soup = BeautifulSoup(html, "html.parser")
    div = soup.find(id = id)               # first element with that id, or None
    if div == None:
        raise ValueError(id + " is not found in " + url)
    text = div.get_text(separator=" ")          # all text inside, tags removed

    clean_text = " ".join(text.split())

    return clean_text

def chunk_words(text, size=500, overlap=50): 
    chunk_list = []
    word_list = text.split()
    word_count = len(word_list)
    for n in range(0, word_count, size - overlap):
        chunk_list.append(" ".join(word_list[n:n + size]))
        if n + size >= word_count:
            break 
    return chunk_list

def store_chunk(chunks, url, col):
    
    id_list = []
    source_list = []
    for i, _ in enumerate(chunks):
        id_list.append(url + "_" + str(i))
        source_list.append({"source": url})

    # Alternative 1 liner - do the same for source_list
    # id_list = [url + "_" + str(i) for i, _ in enumerate(chunks)]

    col.upsert(
        ids=id_list,
        documents=chunks,
        metadatas=source_list
    )

def collection_name(size):
    """500 is the default the app uses. Other sizes get their own collection, so experiments never touch it."""
    return "aws_docs" if size == 500 else f"aws_docs_{size}"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Fetch, chunk and store the AWS docs in Chroma.")
    parser.add_argument("--size", type=int, default=500, help="words per chunk")
    parser.add_argument("--overlap", type=int, default=50, help="words shared by neighbouring chunks")
    args = parser.parse_args()

    texts = {url: fetch_text(url) for url in URLS}   # fetch everything first: a failed page leaves the old data alone

    client = chromadb.PersistentClient(path="./data")
    name = collection_name(args.size)
    if name in [c.name for c in client.list_collections()]:
        client.delete_collection(name)   # start empty: no stale chunks from an earlier chunk size
    col = client.create_collection(name=name)

    total_chunks = 0
    for url, clean_text in texts.items():
        chunk_list = chunk_words(clean_text, size=args.size, overlap=args.overlap)
        total_chunks += len(chunk_list)
        store_chunk(chunk_list, url, col)

    print(f"{name}: {total_chunks} chunks produced, {col.count()} stored")
