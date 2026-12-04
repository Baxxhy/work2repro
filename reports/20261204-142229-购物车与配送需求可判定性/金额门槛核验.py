"""Contrast inclusive documented minima with an otherwise identical strict minimum."""
from decimal import Decimal
checks=[(7,'20','50'),(8,'20','30'),(8,'50','30')]
for task,total,minimum in checks+[(7,'50','50'),(8,'30','30')]:
    x,m=map(Decimal,(total,minimum))
    print(task,total,minimum,x>=m,x>m)
