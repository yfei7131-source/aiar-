/* Research model only. All times are abstract test ticks. No firmware include or target interface. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
enum { RB=1, LB=2, SOC=4, TOPO=8, SENSOR=16, FRESH=32, LOCK_CLEAR=64, HW_PROVEN=128,
       PEAK=256, RESERVE=512, SERIAL=1024, ATOMIC=2048, ALL=4095 };
enum { RF, CAMERA, NV_ACTIVE, NV_CLEAR, OTA_PREPARE, OTA_CHUNK, OTA_ERASE, OTA_COMMIT, KINDS };
struct snapshot {
    unsigned flags, generation, token;
    uint64_t now, sample, max_age, hold, work, safe_end;
};
static int eligible(struct snapshot a, unsigned kind) {
    if (kind>=KINDS || a.flags!=ALL || a.generation!=a.token) return 0;
    if (a.sample>a.now || !a.max_age || a.now-a.sample>=a.max_age) return 0;
    if (a.work==0 || a.safe_end>UINT64_MAX-a.work) return 0;
    return a.hold >= a.work+a.safe_end;
}
int main(void) {
    unsigned accepted=0,total=0,denied=0;
    /* Product of independently variable predicates, a new epoch, sample age and hold boundary. */
    for(unsigned k=0;k<KINDS;k++) for(unsigned f=0;f<=ALL;f++)
    for(unsigned changed=0;changed<2;changed++) for(unsigned age=0;age<4;age++)
    for(unsigned h=0;h<3;h++){
        const uint64_t sample[]={97,96,95,101},hold[]={11,12,13};
        struct snapshot s={f,5+changed,5,100,sample[age],4,hold[h],10,2};
        int pass=eligible(s,k);
        if(pass){
            assert(f==ALL && !changed && age==0 && h!=0);
            accepted++;
        }else denied++;
        total++;
    }
    assert(accepted==2*KINDS && total==786432);
    printf("cartesian=%u eligible=%u denied=%u\n",total,accepted,denied);
    struct snapshot s={ALL,2,2,100,98,4,12,10,2};
    assert(eligible(s,OTA_CHUNK));
    /* Supply disappears then returns between prepare and issue. A level-only recheck misses ABA. */
    s.flags&=~TOPO; ++s.generation;
    assert(!eligible(s,OTA_CHUNK));
    s.flags|=TOPO; ++s.generation;
    assert(s.flags==ALL && !eligible(s,OTA_CHUNK));
    puts("ABA level-only WOULD_ADMIT, epoch DENY until independent reacquisition");
    s.token=s.generation; assert(eligible(s,OTA_CHUNK));
    s.hold=11;assert(!eligible(s,NV_CLEAR) && !eligible(s,OTA_COMMIT));
    s.hold=UINT64_MAX;s.work=UINT64_MAX;assert(!eligible(s,OTA_ERASE));
    s.work=10;s.hold=12;s.flags&=~ATOMIC;assert(!eligible(s,RF));
    puts("hold_short / overflow / non-atomic issue DENIED");
    /* Check-to-use counterexample: a physically unobserved fault after the very last check. */
    s.flags=ALL;assert(eligible(s,OTA_ERASE));unsigned executed_after_sample=0;
    for(unsigned fault=0;fault<12;fault++){
        /* witness against a false reserve certificate: actual backing lasts only until fault */
        if(fault<s.work+s.safe_end)executed_after_sample++;
    }
    assert(executed_after_sample==12);
    puts("FALSE_CERTIFICATE: loss at ticks 0..11 violates 10+2 hold in all 12 placements; sampling alone cannot guarantee power");
    return 0;
}
