import OpenRattle

/-!
# Axiom Audit (`scripts/PrintAxioms.lean`)

Run with:
  (cd openrattle/lean && lake env lean scripts/PrintAxioms.lean)

Every theorem listed below must depend only on standard Lean axioms (`propext`,
`Classical.choice`, `Quot.sound`) — or zero axioms at all — with no `sorryAx`,
no `Lean.ofReduceBool`, and no custom axioms.
-/

#print axioms OpenRattle.ContractModel.effectSet_subset_refl
#print axioms OpenRattle.ContractModel.effectSet_subset_trans
#print axioms OpenRattle.ContractModel.effectSet_empty_subset
#print axioms OpenRattle.ContractModel.effectSet_subset_any
#print axioms OpenRattle.ContractModel.effectSet_union_mono
#print axioms OpenRattle.ContractModel.effectSet_inter_subset_left
#print axioms OpenRattle.ContractModel.effectSet_inter_subset_right
#print axioms OpenRattle.ContractModel.allowance_le_permits
#print axioms OpenRattle.ContractModel.allowance_noMore_le
#print axioms OpenRattle.ContractModel.allowance_le_unrestricted
#print axioms OpenRattle.ContractModel.allowance_heapAborts_le_allocations
#print axioms OpenRattle.ContractModel.allowance_fallible_le_allocations
#print axioms OpenRattle.ContractModel.allowance_allocations_le_calling
#print axioms OpenRattle.ContractModel.allowance_calling_mono
#print axioms OpenRattle.ContractModel.total_implies_never_panics
#print axioms OpenRattle.ContractModel.total_implies_no_syscalls
#print axioms OpenRattle.ContractModel.termination_le_trans
#print axioms OpenRattle.ContractModel.stackBound_le_refl
#print axioms OpenRattle.ContractModel.stackBound_le_trans
#print axioms OpenRattle.ContractModel.stackBound_add_assoc
#print axioms OpenRattle.ContractModel.stackBound_add_mono
#print axioms OpenRattle.ContractModel.chainStackBound_bounded
#print axioms OpenRattle.ContractModel.stackBound_le_of_bounded_right
#print axioms OpenRattle.ContractModel.trustLevel_le_refl
#print axioms OpenRattle.ContractModel.trustLevel_le_trans
#print axioms OpenRattle.ContractModel.trustLevel_meet_le_left
#print axioms OpenRattle.ContractModel.trustLevel_meet_le_right
#print axioms OpenRattle.ContractModel.trustLevel_meet_mono
#print axioms OpenRattle.ContractModel.trustLevel_le_meet
#print axioms OpenRattle.ContractModel.compositeTrust_le_mem
#print axioms OpenRattle.ContractModel.ffi_caps_composite_trust
#print axioms OpenRattle.ContractModel.verifiedCall_trans
#print axioms OpenRattle.ContractModel.verifiedCall_callee_abortFree
#print axioms OpenRattle.ContractModel.nonvacuous_total_abortFree_contract
#print axioms OpenRattle.ContractModel.nonvacuous_verifiedCall
