from huggingface_hub import hf_hub_download

path = hf_hub_download(
    repo_id="bencorn/CICIDS2017",
    repo_type="dataset",
    filename="pcaps/Monday-WorkingHours.pcap",
    local_dir="./datasets"
)

print(f"Downloaded to: {path}")


# (.venv) thomaschoo@Thomass-MacBook-Pro-565 COMP-631 % python -m markov-nids.data.hugging_face
# pcaps/Monday-WorkingHours.pcap: downloading bytes: █████████████████████████████████████████████████████████████████████████████| 9.98GB,  102MB/s  
# pcaps/Monday-WorkingHours.pcap: reconstructing file: 100%|█████████████████████████████████████████████████████████████| 10.8GB / 10.8GB,  190MB/s  
# Downloaded to: /Users/thomaschoo/Downloads/COMP-631/datasets/pcaps/Monday-WorkingHours.pcap