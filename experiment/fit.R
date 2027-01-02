library(ggplot2)
library(jsonlite)
library(emmeans)
library(svglite)
cfg <- read_json("params.json", simplifyVector=TRUE)
d <- cfg$design
set.seed(715)
a <- read.csv("units.csv", colClasses=c("numeric","factor","factor"))
raw <- read.csv("points.csv", colClasses=c("numeric","factor"))
zh <- d$language=="zh"
font <- d$font
theme_set(theme_minimal(base_size=12, base_family=font) + theme(legend.position="none",panel.grid.minor=element_blank()))
palette <- c("#0072B2","#D55E00","#009E73","#CC79A7","#E69F00","#56B4E9","#000000","#F0E442")
paint <- function(p,name){
 if (nlevels(if(name=='block_profiles') a$block else raw$trt)<=length(palette)) p <- p + scale_colour_manual(values=palette)
 ggsave(paste0(name,".svg"),p,device=svglite,width=7,height=5)
 ggsave(paste0(name,".pdf"),p,device=cairo_pdf,width=7,height=5)
 ggsave(paste0(name,".png"),p,width=7,height=5,dpi=400,type="cairo")
}
axis_labels <- labs(x=if(zh)"处理" else d$treatment,y=d$response)
points <- geom_point(position=position_jitter(width=.13,height=0,seed=715),alpha=.54)
base <- ggplot(raw,aes(trt,y,colour=trt))+axis_labels
if(d$diamond) base <- base + stat_summary(fun=mean,geom="point",shape=18,size=4,colour="black")
paint(base+geom_boxplot(outlier.shape=NA,fill=NA)+points,"observations")
paint(base+geom_violin(fill=NA)+points,"violin")
if(file.exists("features.csv")){
 x <- read.csv("features.csv",check.names=FALSE)
 z <- as.data.frame(as.table(cor(x)))
 paint(ggplot(z,aes(Var1,Var2,fill=Freq))+geom_tile()+geom_text(aes(label=round(Freq,2)))+scale_fill_gradient2(low="#0072B2",high="#D55E00",limits=c(-1,1))+labs(x=NULL,y=NULL),"correlation")
 pc <- prcomp(x,scale.=TRUE)
 pct <- round(100*pc$sdev^2/sum(pc$sdev^2),1)
 paint(ggplot(data.frame(pc$x,trt=a$trt),aes(PC1,PC2,colour=trt))+geom_point(size=3)+labs(x=paste("PC1",pct[1],"%"),y=paste("PC2",pct[2],"%"))+theme(legend.position="right"),"pca")
}
if(cfg$mode!="describe"){
 if(cfg$audit$mixed){
  library(lme4)
  fit <- lmer(y~trt+(1|block),a)
  if(isSingular(fit)||length(fit@optinfo$conv$lme4$messages)>0||fit@optinfo$conv$opt!=0) stop("singular_or_unstable")
  emm <- emmeans(fit,~trt,lmer.df="asymptotic")
  tests <- list(variance=as.data.frame(VarCorr(fit)))
 } else {
  fit <- if(d$kind=="RCBD") lm(y~block+trt,a) else lm(y~trt,a)
  emm <- emmeans(fit,~trt)
  tab <- anova(fit)
  tests <- list(F_reference=tab["trt","F value"],p_reference=tab["trt","Pr(>F)"])
 }
 ci <- as.data.frame(confint(emm))
 if(cfg$audit$mixed) names(ci)[(ncol(ci)-1):ncol(ci)] <- c("lower.CL","upper.CL")
 paint(ggplot(ci,aes(trt,emmean,colour=trt))+geom_pointrange(aes(ymin=lower.CL,ymax=upper.CL))+axis_labels,"means95")
 if(d$kind=="RCBD") paint(ggplot(a,aes(trt,y,group=block,colour=block))+geom_line()+geom_point()+axis_labels+theme(legend.position="right"),"block_profiles")
 diag <- data.frame(pred=fitted(fit),e=residuals(fit))
 paint(ggplot(diag,aes(pred,e))+geom_hline(yintercept=0,linetype=2)+geom_point()+labs(x=if(zh)"拟合值" else "Fitted",y=if(zh)"残差" else "Residual"),"residuals")
 paint(ggplot(diag,aes(sample=e))+stat_qq()+stat_qq_line(),"qq")
 write_json(c(tests,list(means=ci,tukey=as.data.frame(summary(pairs(emm),adjust="tukey",infer=c(TRUE,TRUE))),residual_sd=sigma(fit))),"r.json",digits=15,auto_unbox=TRUE)
}
capture.output(sessionInfo(),file="session.txt")
