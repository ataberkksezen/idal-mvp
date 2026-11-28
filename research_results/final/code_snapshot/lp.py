"""Small dense LP solver (two-phase simplex, Bland's rule). Standard library only; pure math,
shared by the oracle and by deployable policies that plan with their own estimates."""
TOL=1e-9

def lp_min(c,A_ub,b_ub,A_eq,b_eq):
    """Minimise c.x s.t. A_ub x <= b_ub, A_eq x = b_eq, x >= 0 (all b >= 0).
    Returns ('optimal', x, value) or ('infeasible', None, None)."""
    n=len(c); m1=len(A_ub); m2=len(A_eq); ncol=n+m1+m2
    T=[]; basis=[]
    for i in range(m1):
        row=list(A_ub[i])+[0.]*(m1+m2)+[float(b_ub[i])]; row[n+i]=1.; T.append(row); basis.append(n+i)
    for i in range(m2):
        row=list(A_eq[i])+[0.]*(m1+m2)+[float(b_eq[i])]; row[n+m1+i]=1.; T.append(row); basis.append(n+m1+i)
    def run(obj,allowed):
        while True:
            enter=next((j for j in range(ncol) if allowed[j] and obj[j]<-TOL),None)
            if enter is None: return True
            best=None
            for i,row in enumerate(T):
                if row[enter]>TOL:
                    ratio=row[-1]/row[enter]
                    if best is None or ratio<best[0]-TOL or (abs(ratio-best[0])<=TOL and basis[i]<basis[best[1]]): best=(ratio,i)
            if best is None: return False   # unbounded (cannot happen: costs >= 0)
            pivot(best[1],enter,obj)
    def pivot(r,col,obj):
        pr=T[r]; pv=pr[col]
        for j in range(len(pr)): pr[j]/=pv
        for row in T+[obj]:
            if row is not pr and abs(row[col])>1e-15:
                f=row[col]
                for j in range(len(row)): row[j]-=f*pr[j]
        basis[r]=col
    # Phase 1: minimise the sum of artificials.
    obj=[0.]*(ncol+1)
    for j in range(n+m1,ncol): obj[j]=1.
    for i in range(m1,m1+m2):
        for j in range(ncol+1): obj[j]-=T[i][j]
    run(obj,[True]*ncol)
    if -obj[-1]>1e-7*max(1.,sum(b_eq)): return 'infeasible',None,None
    for i,b in enumerate(basis):   # drive zero-valued artificials out of the basis
        if b>=n+m1:
            col=next((j for j in range(n+m1) if abs(T[i][j])>1e-9),None)
            if col is not None: pivot(i,col,obj)
    obj=[float(x) for x in c]+[0.]*(m1+m2)+[0.]
    for i,b in enumerate(basis):
        if obj[b]:
            f=obj[b]
            for j in range(ncol+1): obj[j]-=f*T[i][j]
    run(obj,[j<n+m1 for j in range(ncol)])
    x=[0.]*n
    for i,b in enumerate(basis):
        if b<n: x[b]=T[i][-1]
    return 'optimal',x,sum(ci*xi for ci,xi in zip(c,x))

