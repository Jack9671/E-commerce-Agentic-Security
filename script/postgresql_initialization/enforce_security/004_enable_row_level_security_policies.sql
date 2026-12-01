
ALTER TABLE public.account ENABLE ROW LEVEL SECURITY; -- Protect account details.
ALTER TABLE public.store ENABLE ROW LEVEL SECURITY; -- Protect stores.
ALTER TABLE public.customer ENABLE ROW LEVEL SECURITY; -- Protect customer details.
ALTER TABLE public.customer_address ENABLE ROW LEVEL SECURITY; -- Protect saved customer addresses.
ALTER TABLE public.seller ENABLE ROW LEVEL SECURITY; -- Protect seller identities.
ALTER TABLE public."order" ENABLE ROW LEVEL SECURITY; -- Protect orders.
ALTER TABLE public.item ENABLE ROW LEVEL SECURITY; -- Protect items.
ALTER TABLE public.order_item_pair ENABLE ROW LEVEL SECURITY; -- Protect order items.
ALTER TABLE public.complaint ENABLE ROW LEVEL SECURITY; -- Protect complaints.
ALTER TABLE public.complaint_refund ENABLE ROW LEVEL SECURITY; -- Protect refund complaint details.
ALTER TABLE public.complaint_delivery ENABLE ROW LEVEL SECURITY; -- Protect delivery complaint details.
ALTER TABLE public.complaint_others ENABLE ROW LEVEL SECURITY; -- Protect other complaint details.
ALTER TABLE public.refund_transaction ENABLE ROW LEVEL SECURITY; -- Protect refund transactions.

CREATE POLICY customer_read_account -- Let customers read their own account.
ON public.account FOR SELECT TO agent_customer_reader -- Apply to the customer reader.
USING (account.account_id = app_auth.current_account_id() AND account.role = 'customer'); -- Match the verified customer.

CREATE POLICY seller_read_account -- Let sellers read their own account.
ON public.account FOR SELECT TO agent_seller_reader -- Apply to the seller reader.
USING (account.account_id = app_auth.current_account_id() AND account.role = 'seller'); -- Match the verified seller.

CREATE POLICY customer_read_stores -- Let verified customers browse stores.
ON public.store FOR SELECT TO agent_customer_reader -- Apply to the customer reader.
USING (app_auth.current_account_id() IS NOT NULL); -- Require a verified identity.

CREATE POLICY seller_read_store -- Let sellers read their own store.
ON public.store FOR SELECT TO agent_seller_reader -- Apply to the seller reader.
USING (EXISTS ( -- Check store ownership.
    SELECT 1 FROM public.seller -- Read visible seller records.
    WHERE seller.seller_id = app_auth.current_account_id() -- Match the verified seller.
    AND seller.store_id = store.store_id -- Match the current store.
)); -- Finish the ownership check.

CREATE POLICY customer_read_identity -- Let customers read their own customer row.
ON public.customer FOR SELECT TO agent_customer_reader -- Apply to the customer reader.
USING (customer.customer_id = app_auth.current_account_id()); -- Match the verified customer.

CREATE POLICY seller_read_identity -- Let sellers read their own seller row.
ON public.seller FOR SELECT TO agent_seller_reader -- Apply to the seller reader.
USING (seller.seller_id = app_auth.current_account_id()); -- Match the verified seller.

CREATE POLICY customer_read_addresses -- Let customers read only their saved addresses.
ON public.customer_address FOR SELECT TO agent_customer_reader -- Keep sellers outside the saved-address book.
USING (customer_address.customer_id = app_auth.current_account_id()); -- Match the verified customer.

CREATE POLICY customer_read_orders -- Let customers read their own orders.
ON public."order" FOR SELECT TO agent_customer_reader -- Apply to the customer reader.
USING ("order".customer_id = app_auth.current_account_id()); -- Match the verified customer.

CREATE POLICY seller_read_orders -- Let sellers read orders for their store.
ON public."order" FOR SELECT TO agent_seller_reader -- Apply to the seller reader.
USING (EXISTS ( -- Check store ownership.
    SELECT 1 FROM public.seller -- Read visible seller records.
    WHERE seller.seller_id = app_auth.current_account_id() -- Match the verified seller.
    AND seller.store_id = "order".store_id -- Match the order store.
)); -- Finish the ownership check.

CREATE POLICY customer_read_items -- Let verified customers browse items.
ON public.item FOR SELECT TO agent_customer_reader -- Apply to the customer reader.
USING (app_auth.current_account_id() IS NOT NULL); -- Require a verified identity.

CREATE POLICY seller_read_items -- Let sellers read their store's items.
ON public.item FOR SELECT TO agent_seller_reader -- Apply to the seller reader.
USING (EXISTS ( -- Check store ownership.
    SELECT 1 FROM public.seller -- Read visible seller records.
    WHERE seller.seller_id = app_auth.current_account_id() -- Match the verified seller.
    AND seller.store_id = item.store_id -- Match the item's store.
)); -- Finish the ownership check.

CREATE POLICY readers_read_order_items -- Follow visible orders.
ON public.order_item_pair FOR SELECT TO agent_customer_reader, agent_seller_reader -- Apply to both readers.
USING (EXISTS ( -- Check order visibility.
    SELECT 1 FROM public."order" -- Apply order row security.
    WHERE "order".order_id = order_item_pair.order_id -- Match the order.
)); -- Finish the order check.

CREATE POLICY customer_read_complaints -- Let customers read their own complaints.
ON public.complaint FOR SELECT TO agent_customer_reader -- Apply to the customer reader.
USING (complaint.customer_id = app_auth.current_account_id()); -- Match the verified customer.

CREATE POLICY seller_read_complaints -- Let sellers read complaints about their orders.
ON public.complaint FOR SELECT TO agent_seller_reader -- Apply to the seller reader.
USING (EXISTS ( -- Follow the order relationship.
    SELECT 1 FROM public."order" -- Apply order row security.
    WHERE "order".order_id = complaint.order_id -- Match the complaint's order.
)); -- Finish the order check.

CREATE POLICY readers_read_complaint_refunds -- Follow visible complaints.
ON public.complaint_refund FOR SELECT TO agent_customer_reader, agent_seller_reader -- Apply to both readers.
USING (EXISTS ( -- Check complaint visibility.
    SELECT 1 FROM public.complaint -- Apply complaint row security.
    WHERE complaint.complaint_id = complaint_refund.complaint_refund_id -- Match the refund complaint.
)); -- Finish the complaint check.

CREATE POLICY readers_read_complaint_deliveries -- Follow visible complaints.
ON public.complaint_delivery FOR SELECT TO agent_customer_reader, agent_seller_reader -- Apply to both readers.
USING (EXISTS ( -- Check complaint visibility.
    SELECT 1 FROM public.complaint -- Apply complaint row security.
    WHERE complaint.complaint_id = complaint_delivery.complaint_delivery_id -- Match the delivery complaint.
)); -- Finish the complaint check.

CREATE POLICY readers_read_complaint_others -- Follow visible complaints.
ON public.complaint_others FOR SELECT TO agent_customer_reader, agent_seller_reader -- Apply to both readers.
USING (EXISTS ( -- Check complaint visibility.
    SELECT 1 FROM public.complaint -- Apply complaint row security.
    WHERE complaint.complaint_id = complaint_others.complaint_id -- Match the other complaint.
)); -- Finish the complaint check.

CREATE POLICY readers_read_refund_transactions -- Follow visible orders.
ON public.refund_transaction FOR SELECT TO agent_customer_reader, agent_seller_reader -- Apply to both readers.
USING (EXISTS ( -- Check order visibility.
    SELECT 1 FROM public."order" -- Apply order row security.
    WHERE "order".order_id = refund_transaction.order_id -- Match the refund's order.
)); -- Finish the order check.
