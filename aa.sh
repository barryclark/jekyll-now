
gh search issues --assignee @me --state open --json repository,id,title | jq .[0].title

write a bash script to fetch the first github issue using the gh cli, cd to the directory for that repository and call copilot using the issue title as the prompt, then create a pr with the code changes