def Chunk(file_path):
    MSS = 1000
    ISN = 100
    with open(file_path,"rb") as file:
        seq_num = ISN + 1
        
        while True:
            chunk = file.read(MSS)
            if not chunk:
                break
            
            print("chunk_size:", len(chunk))
            print("Sequence Number:", seq_num)
            seq_num += 1
            yield seq_num, chunk
for seq_num, chunk in Chunk("test.txt"):
    pass