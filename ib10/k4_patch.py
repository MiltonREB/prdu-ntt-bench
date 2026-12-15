"""K4: isolated scheduling ablation of the public rooted bridge."""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
old=""" while(h<z.n/2){
  if(h*4<=z.n/2){p.stage(z.buf,h,false,true,1);h*=4;}
  else{p.stage(z.buf,h,false,false,1);h*=2;}
 }"""
new=""" #if K4_MODE==2
 if(h<z.n/2){p.stage(z.buf,h,false,false,1);h*=2;}
 #endif
 while(h<z.n/2){
  if(K4_MODE!=1 && h*4<=z.n/2){p.stage(z.buf,h,false,true,1);h*=4;}
  else{p.stage(z.buf,h,false,false,1);h*=2;}
 }"""
assert s.count(old)==1
Path(sys.argv[2]).write_text(s.replace(old,new))
