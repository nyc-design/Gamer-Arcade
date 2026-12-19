/* Reuse the pinned public-API harness without changing its tests or expectations.
 * Run each case in a fresh process because an illegal write loses its context. */
#include <stdbool.h>
#define main upstream_video_encode_main
#include "test-video-encode.c"
#undef main

static void make_plane(uint32_t handle, uint32_t format, unsigned width, unsigned height)
{
   make_res(handle, TEST_PIPE_TEXTURE_2D, format,
            VIRGL_BIND_SAMPLER_VIEW | VIRGL_BIND_RENDER_TARGET, width, height, NULL, 0);
}

static void release_plane(uint32_t handle)
{
   virgl_renderer_ctx_detach_resource(1, handle);
   virgl_renderer_resource_unref(handle);
}

static void begin_picture(void)
{
   emit(c, VIRGL_CMD0(VIRGL_CCMD_BEGIN_FRAME, 0, 2));
   emit(c, 10);
   emit(c, BUF);
}

static void destroy_picture(void)
{
   emit(c, VIRGL_CMD0(VIRGL_CCMD_DESTROY_VIDEO_BUFFER, 0, 1));
   emit(c, BUF);
}

int main(int argc, char **argv)
{
   if (argc != 2)
      return 2;
   const char *mode = argv[1];
   bool edge = !strcmp(mode, "edge");
   bool wrong = !strcmp(mode, "wrong-plane");
   bool mismatch = !strcmp(mode, "wrong-size");
   bool replace = !strcmp(mode, "replaced");
   bool busy = !strcmp(mode, "busy");
   if (!edge && !wrong && !mismatch && !replace && !busy && strcmp(mode, "retire"))
      return 2;

   static int cookie;
   main_ctx = soft_gl_context(NULL);
   if (!main_ctx || CGLSetCurrentContext(main_ctx))
      return 1;
   soft_gl_require();
   if (virgl_renderer_init(&cookie, VIRGL_RENDERER_USE_VIDEO, &callbacks) ||
       !offered(G_HEVC_MAIN) || virgl_renderer_context_create(1, 4, "venc"))
      return 1;
   c = calloc(1, sizeof(*c));
   if (!c)
      return 1;
   unsigned width = edge ? 1920 : W, height = edge ? 1088 : H;
   make_plane(R_Y, VIRGL_FORMAT_R8_UNORM, width, height);
   make_plane(R_UV, wrong ? VIRGL_FORMAT_R8_UNORM : VIRGL_FORMAT_R8G8_UNORM,
              width / 2, height / 2 + mismatch);
   make_res(R_DESC, TEST_PIPE_BUFFER, VIRGL_FORMAT_R8_UNORM, VIRGL_BIND_CUSTOM,
            sizeof(desc), 1, &desc, sizeof(desc));
   make_res(R_CODED, TEST_PIPE_BUFFER, VIRGL_FORMAT_R8_UNORM, 0, sizeof(coded), 1,
            coded, sizeof(coded));
   make_res(R_FEED, TEST_PIPE_BUFFER, VIRGL_FORMAT_R8_UNORM, VIRGL_BIND_CUSTOM,
            sizeof(feed), 1, &feed, sizeof(feed));
   create_codec(10, G_HEVC_MAIN, width, height);
   emit(c, VIRGL_CMD0(VIRGL_CCMD_CREATE_VIDEO_BUFFER, 0, 6));
   emit(c, BUF);
   emit(c, VIRGL_FORMAT_Y8_U8V8_420_UNORM);
   emit(c, width);
   emit(c, height);
   emit(c, R_Y);
   emit(c, R_UV);
   check(submit(c) == 0, "the buffer registration command was dispatched");

   if (replace) {
      release_plane(R_Y);
      make_plane(R_Y, VIRGL_FORMAT_R8_UNORM, width, height);
   }
   if (edge) {
      /* Keep the bottom padding bright. Scaling would move the black stripe and
       * expose the padding. A centred crop would remove the white top border. */
      static uint8_t luma[1088][1920], chroma[544][1920];
      memset(chroma, 128, sizeof(chroma));
      for (unsigned row = 0; row < height; row++)
         memset(luma[row], row < 4 || row >= 1080 ? 235 : row >= 1072 ? 16 : 112, width);
      struct virgl_box box = { .w = width, .h = height, .d = 1 };
      struct iovec data = { luma, sizeof(luma) };
      check(!virgl_renderer_transfer_write_iov(R_Y, 1, 0, width, 0, &box, 0, &data, 1),
            "the luma plane contains the asymmetric border");
      box.w /= 2;
      box.h /= 2;
      data = (struct iovec){ chroma, sizeof(chroma) };
      check(!virgl_renderer_transfer_write_iov(R_UV, 1, 0, width, 0, &box, 0, &data, 1),
            "the chroma plane is neutral");
   } else {
      make_picture(0, y, uv);
      emit_plane(c, R_Y, W, H, 1, y);
   }
   begin_picture();
   if (busy) {
      /* BEGIN_FRAME holds the surface deterministically. No timing race with a
       * hardware callback can turn this partial write into a permitted one. */
      destroy_picture();
      emit_plane(c, R_Y, 4, 1, 1, y);
      check(virgl_renderer_submit_cmd(c->dw, 1, c->n) != 0,
            "destroying the video handle did not unlock an in-flight plane");
   } else {
      struct virgl_h265_enc_picture_desc *picture = &desc.h265_enc;
      picture->base.profile = G_HEVC_MAIN;
      picture->base.entry_point = G_ENTRYPOINT_ENCODE;
      picture->rc.rate_ctrl_method = rc_normal.method;
      picture->rc.target_bitrate = rc_normal.bitrate;
      picture->rc.frame_rate_num = 30;
      picture->rc.frame_rate_den = 1;
      picture->seq.intra_period = 30;
      picture->picture_type = PIC_IDR;
      picture->seq.conformance_window_flag = edge;
      picture->seq.conf_win_bottom_offset = edge ? 4 : 0;
      memset(&feed, 0xaa, sizeof(feed));
      emit(c, VIRGL_CMD0(VIRGL_CCMD_ENCODE_BITSTREAM, 0, 5));
      emit(c, 10);
      emit(c, BUF);
      emit(c, R_CODED);
      emit(c, R_DESC);
      emit(c, R_FEED);
      emit(c, VIRGL_CMD0(VIRGL_CCMD_END_FRAME, 0, 2));
      emit(c, 10);
      emit(c, BUF);
      destroy_picture();
      check(!virgl_renderer_submit_cmd(c->dw, 1, c->n), "the picture was submitted");
      release_plane(R_Y);
      release_plane(R_UV);
      check(!wait_fence(), "the fence retired after both plane handles were removed");
      if (wrong || mismatch || replace) {
         check(feed.stat == VIRGL_VIDEO_ENCODE_STAT_FAILURE && !feed.coded_size,
               "an invalid or replaced plane produced explicit failure feedback");
      } else {
         check(feed.stat == VIRGL_VIDEO_ENCODE_STAT_SUCCESS && feed.coded_size &&
               feed.coded_size <= sizeof(coded), "the job retained both planes through completion");
         if (edge && !failures) {
            FILE *output = fopen("edge.hevc", "wbx");
            check(output && fwrite(coded, 1, feed.coded_size, output) == feed.coded_size &&
                  !fclose(output), "the cropped test picture was saved");
         }
      }
   }
   virgl_renderer_context_destroy(1);
   if (busy) {
      virgl_renderer_resource_unref(R_Y);
      virgl_renderer_resource_unref(R_UV);
   }
   for (unsigned handle = R_DESC; handle <= R_FEED; handle++)
      virgl_renderer_resource_unref(handle);
   free(c);
   virgl_renderer_cleanup(&cookie);
   return failures != 0;
}
