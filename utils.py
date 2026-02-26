# utils.py
CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

def encode(num: int) -> str:
    if num == 0: return CHARS[0]
    arr = []
    while num:
        num, rem = divmod(num, 62)
        arr.append(CHARS[rem])
    arr.reverse()
    return ''.join(arr)

# 테스트: encode(1000) -> 'g8'
print(encode(10000000))