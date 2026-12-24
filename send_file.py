def Chunk(file_path, isn):
    MSS = 1000
    
    with open(file_path,"rb") as file:
        seq_num = isn + 1
        
        while True:
            chunk = file.read(MSS)
            if not chunk:
                break
            
    
            yield seq_num, chunk

            seq_num += 1

