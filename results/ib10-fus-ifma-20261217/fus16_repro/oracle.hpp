using V=std::vector<U>;
constexpr U Q=1125899831345153ULL;
U prod(U a,U b){return (__uint128_t(a)*b)%Q;}
U power(U a,U e){U r=1;while(e){if(e&1)r=prod(r,a);a=prod(a,a);e>>=1;}return r;}
void fft(V& a,U root){size_t n=a.size();for(size_t i=1,j=0;i<n;i++){size_t bit=n>>1;while(j&bit){j^=bit;bit>>=1;}j^=bit;if(i<j)std::swap(a[i],a[j]);}for(size_t len=2;len<=n;len*=2){U step=power(root,n/len);for(size_t i=0;i<n;i+=len){U w=1;for(size_t j=0;j<len/2;j++){U u=a[i+j],v=prod(a[i+j+len/2],w);a[i+j]=(u+v)%Q;a[i+j+len/2]=(u+Q-v)%Q;w=prod(w,step);}}}}
V oracle(V a,V b,U psi){size_t n=a.size();U w=1;for(size_t i=0;i<n;i++){a[i]=prod(a[i],w);b[i]=prod(b[i],w);w=prod(w,psi);}U root=prod(psi,psi);fft(a,root);fft(b,root);for(size_t i=0;i<n;i++)a[i]=prod(a[i],b[i]);fft(a,power(root,Q-2));U inv=power(psi,Q-2);w=power(n,Q-2);for(auto& x:a){x=prod(x,w);w=prod(w,inv);}return a;}
