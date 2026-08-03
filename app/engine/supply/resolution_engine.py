# Actualiza decisiones según transferencias reales.
def apply_transfers_to_decisions(
    decisions,
    transfers
):

    for decision in decisions:

        transferred_quantity = 0

        for transfer in transfers:

            same_branch = (
                transfer.receiver_branch
                ==
                decision.branch
            )

            same_product = (
                transfer.product_code
                ==
                decision.product_code
            )

            same_size = (
                transfer.size
                ==
                decision.size
            )

            if (
                same_branch
                and
                same_product
                and
                same_size
            ):

                transferred_quantity += (
                    transfer.quantity
                )

        decision.replenished = (
            transferred_quantity
        )

        decision.residual_need = max(

            decision.needed
            -
            transferred_quantity,

            0
        )

    return decisions