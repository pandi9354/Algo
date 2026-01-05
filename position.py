from alice_blue import AliceBlue

with open("access_token_912455.txt", "r") as f:
    session_id = f.read().strip()   # VERY IMPORTANT

alice = AliceBlue(
    username="912455",
    session_id=session_id
)

positions = alice.get_netwise_positions()
print(positions)
