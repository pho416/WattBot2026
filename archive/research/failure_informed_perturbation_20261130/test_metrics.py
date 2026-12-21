from math import isclose

def displacement(lengths,order):
 before=[];n=0
 for x in lengths:before.append(n);n+=x
 after={};p=0
 for i in order:after[i]=p;p+=lengths[i]
 return sum(lengths[i]*abs(after[i]-before[i]) for i in range(len(lengths)))/(n*n)

def test_forward_insertion_identity():
 for lengths,src,dst in [([3,7,5,11],3,1),([2,100,5],2,0),([17,1],1,0)]:
  order=list(range(len(lengths)));order.insert(dst,order.pop(src));total=sum(lengths);cross=sum(lengths[dst:src]);assert isclose(displacement(lengths,order),2*lengths[src]*cross/(total*total))

def test_identity_and_long_short_counterexample():
 lengths=[10,1000,10];assert displacement(lengths,[0,1,2])==0;assert displacement(lengths,[2,0,1])>0
